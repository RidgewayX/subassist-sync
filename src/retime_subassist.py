#!/usr/bin/env python3
"""Retime supported SubAssist Text+ captions in a new Resolve project export."""
import argparse
import json
import math
import re
import struct
import xml.etree.ElementTree as ET
import zipfile
import zlib
from pathlib import Path

FPS = 24000 / 1001
TOOL = re.compile(r"(?<!\w)(Text\d+(?:Size|Opacity\d+)) = BezierSpline \{")
KEY = re.compile(r"(\[)(-?\d+)(\] = \{ )([-\d.eE+]+)")
HANDLE = re.compile(r"([LR]H = \{ )([-\d.eE+]+)(,)")
WORD = re.compile(r'(Text\d+) = TextPlus \{.*?StyledText = Input \{ Value = "([^"]+)"')
ANIMATION = re.compile(r"(?<!\w)(\w+) = (BezierSpline|XYPath)\s*\{")


def shift_keys(text, shift):
    text = KEY.sub(lambda m: f"{m[1]}{int(m[2])+shift}{m[3]}{m[4]}", text)
    return HANDLE.sub(lambda m: f"{m[1]}{float(m[2])+shift:.15g}{m[3]}", text)


def block_end(text, start):
    level = 1
    for m in re.finditer(r'"(?:[^"\\]|\\.)*"|[{}]', text[start:]):
        level += {"{": 1, "}": -1}.get(m[0], 0)
        if level == 0:
            return start + m.end()
    raise ValueError("Unclosed Fusion tool")


def unpack(value):
    data = zlib.decompress(bytes.fromhex(value)[4:])
    first = data.index(b"Composition {")
    end = data.index(b"\x00", first)
    length = struct.unpack_from(">I", data, first-4)[0]
    stream = data[end+5:]
    trees = zlib.decompress(stream)
    if len(trees) != struct.unpack_from("<I", data, end+1)[0] or first+length != len(data):
        raise ValueError("Unrecognized Fusion composition encoding")
    return data[:first-4], data[first:end].decode(), trees.decode()


def pack(prefix, header, trees):
    graph = trees.encode()
    body = header.encode() + b"\x00" + struct.pack("<I", len(graph)) + zlib.compress(graph)
    data = prefix + struct.pack(">I", len(body)) + body
    return (struct.pack(">I", len(data)) + zlib.compress(data)).hex()


def frame(t):
    return math.floor(float(t) * FPS + .5)


def norm(word):
    return re.sub(r"\W", "", word).casefold()


def active_sequence(archive):
    project_data = archive.read("project.xml")
    handles_xml = re.search(rb"<TimelineHandleVec>.*?</TimelineHandleVec>", project_data, re.S)
    if handles_xml is None:
        raise ValueError("Could not find the project timeline list")
    project = ET.fromstring(handles_xml[0])
    handles = project.findall("Element")
    index_match = re.search(rb"<CurrentTimelineIndex>(-?\d+)</CurrentTimelineIndex>", project_data)
    index = int(index_match[1]) if index_match else 0
    if not 0 <= index < len(handles):
        raise ValueError("The export has no active timeline. Select an Edit timeline, then retry.")
    for entry in archive.namelist():
        if not entry.startswith("MediaPool/") or not entry.endswith(".xml"):
            continue
        timeline = re.search(rb'<Sm2Timeline DbId="' + re.escape(handles[index].text.encode()) +
                             rb'">.*?</Sm2Timeline>', archive.read(entry), re.S)
        if timeline:
            sequence = re.search(rb'<Sm2Sequence DbId="([^"]+)">', timeline[0])
            if sequence:
                return sequence[1].decode()
    raise ValueError("Could not resolve the active timeline in the project export.")


def composition_rate(header, archive, sequence):
    frame_format = re.search(r"FrameFormat\s*=\s*\{([^}]*)\}", header)
    explicit = re.search(r"\bRate\s*=\s*([\d.]+)", frame_format[1] if frame_format else "")
    if explicit:
        return float(explicit[1])
    for name in archive.namelist():
        if not name.startswith("MediaPool/") or not name.endswith(".xml"):
            continue
        block = re.search(rb'<Sm2Sequence DbId="' + re.escape(sequence.encode()) +
                          rb'">.*?</Sm2Sequence>', archive.read(name), re.S)
        if block:
            rate = re.search(rb'<FrameRate>([a-fA-F0-9]{32})</FrameRate>', block[0])
            if rate:
                value = struct.unpack_from("<d", bytes.fromhex(rate[1].decode()))[0]
                if math.isfinite(value) and value > 0:
                    return value
    raise ValueError("The caption omits its frame rate and the selected timeline has no valid frame rate.")


def opacity_half(spline):
    return next((int(k[2]) for k in KEY.finditer(spline) if float(k[4]) >= .5), None)


def word_animation_spans(graph, words):
    animations = {m[1]: (m[2], m.end(), block_end(graph, m.end())) for m in ANIMATION.finditer(graph)}
    spans = {name: (start, end) for name, (kind, start, end) in animations.items()
             if kind == "BezierSpline" and re.fullmatch(r"Text\d+(?:Size|Opacity\d+)", name)}
    supported = set(spans)
    for tool, _ in words:
        node = re.search(rf"(?<!\w){tool} = TextPlus \{{", graph)
        center = re.search(r'\bCenter = Input \{ SourceOp = "(XYPath\d+)"',
                           graph[node.end():block_end(graph, node.end())])
        if center is None or center[1] not in animations:
            continue
        path = center[1]
        kind, start, end = animations[path]
        if kind != "XYPath":
            continue
        for axis, source in re.findall(r'\b([XY]) = Input \{ SourceOp = "(\w+)"', graph[start:end]):
            if source == f"{tool}LayoutCenter{path}{axis}" and source in animations:
                spline_kind, lo, hi = animations[source]
                if spline_kind == "BezierSpline":
                    spans[source] = (lo, hi)
                    supported.add(source)
                    supported.add(path)
    if animations.keys() - supported:
        raise ValueError("This look has unsupported animated controls: " + ", ".join(sorted(animations.keys() - supported)))
    return spans


def shared_entrance(graph, words):
    for tool, _ in words:
        text = re.search(rf"(?<!\w){tool} = TextPlus \{{", graph)
        if "Opacity1 = Input" in graph[text.end():block_end(graph, text.end())]:
            return False
    return len(words) > 1


def repair_incomplete_entrances(graph, words):
    # In a clipped SubAssist title, a final word can have only the start of
    # its fade, or a static opacity of zero. Recover the existing look's curve
    # from a complete peer in the same caption.
    repairs = []
    for tool, word in words:
        spans = {m[1]: (m.start(), m.end(), block_end(graph, m.end())) for m in TOOL.finditer(graph)}
        own = spans.get(tool+"Opacity1")
        if own and opacity_half(graph[own[1]:own[2]]) is not None:
            continue
        if tool == words[0][0] and not own:
            text = re.search(rf"(?<!\w){tool} = TextPlus \{{", graph)
            inputs = graph[text.end():block_end(graph, text.end())]
            if "Opacity1 = Input" not in inputs:
                # Default fill opacity is visible from the first title frame.
                continue
        matches = []
        for peer, _ in words:
            span = spans.get(peer+"Opacity1")
            if span and opacity_half(graph[span[1]:span[2]]) is not None:
                matches.append(peer)
        if not matches:
            text = re.search(rf"(?<!\w){tool} = TextPlus \{{", graph)
            local = graph[text.end():block_end(graph, text.end())]
            if len(words) == 1 and re.search(r"Opacity1 = Input \{ Value = (?:1|0\.[5-9]\d*)", local):
                continue
            if len(words) == 1 and "Opacity1 = Input" not in local:
                continue
            raise ValueError(f"Cannot recover the entrance for {word!r}.")
        peer = matches[-1]
        for channel in ("Opacity1", "Opacity3"):
            donor = spans.get(peer+channel)
            if not donor:
                continue
            own = spans.get(tool+channel)
            if own:
                # Recalculate positions after the previous replacement.
                current = next(m for m in TOOL.finditer(graph) if m[1] == tool+channel)
                donor_match = next(m for m in TOOL.finditer(graph) if m[1] == peer+channel)
                replacement = graph[donor_match.end():block_end(graph, donor_match.end())]
                graph = graph[:current.end()] + replacement + graph[block_end(graph, current.end()):]
            else:
                donor_match = next(m for m in TOOL.finditer(graph) if m[1] == peer+channel)
                spline = graph[donor_match.start():block_end(graph, donor_match.end())]
                spline = spline.replace(peer+channel, tool+channel, 1)
                word_match = re.search(rf"(?<!\w){tool} = TextPlus \{{", graph)
                finish = block_end(graph, word_match.end())
                local = graph[word_match.end():finish]
                connection = f'{channel} = Input {{ SourceOp = "{tool+channel}", Source = "Value",'
                if f"{channel} = Input" not in local:
                    local = local.replace("Inputs = {", "Inputs = { " + connection + " },", 1)
                elif re.search(rf"{channel} = Input \{{ Value = 0,", local):
                    local = re.sub(rf"{channel} = Input \{{ Value = 0,", lambda _: connection, local, count=1)
                else:
                    raise ValueError(f"Unrecognized static shading for {word!r}.")
                graph = graph[:word_match.end()] + local + ", " + spline + graph[finish:]
        repairs.append(word)
    return graph, repairs


def transform(source, alignment, destination, clip_count=None, track_name="SubAssist",
              sequence=None, diagnostics=None):
    cursor = 0
    selected = []
    rows = []
    with zipfile.ZipFile(source) as zin, zipfile.ZipFile(destination, "x", zipfile.ZIP_DEFLATED) as zout:
        sequence = sequence or active_sequence(zin)
        for name in zin.namelist():
            data = zin.read(name)
            if name.startswith("SeqContainer/") and name.endswith(".xml") and sequence.encode() in data:
                root = ET.fromstring(data)
                changed = False
                for track in root.iter("Sm2TiTrack"):
                    if track.findtext("UserDefinedName") != track_name or track.findtext("Sequence") != sequence:
                        continue
                    if selected:
                        raise ValueError("More than one matching caption track")
                    clips = [it[0] for it in track.find("Items") if len(it) and it[0].tag == "Sm2TiVideoClip"]
                    clips.sort(key=lambda it: int(it.findtext("Start")))
                    count = clip_count or len(clips)
                    if count > len(clips):
                        raise ValueError("Requested more captions than are on the track")
                    for clip in clips[:count]:
                        element = clip.find(".//CompositionBA")
                        prefix, header, graph = unpack(element.text)
                        rate = composition_rate(header, zin, sequence)
                        words = WORD.findall(graph)
                        if not words:
                            raise ValueError("Expected separate word Text+ layers")
                        shared = shared_entrance(graph, words)
                        graph, repairs = (graph, []) if shared else repair_incomplete_entrances(graph, words)
                        spans = word_animation_spans(graph, words)
                        offsets = {}
                        old_start, old_length = int(clip.findtext("Start")), int(clip.findtext("Duration"))
                        for tool, word in words:
                            aligned = alignment[cursor]
                            cursor += 1
                            if norm(word) != norm(aligned["word"]):
                                raise ValueError(f"Word mismatch at word {cursor}: {word!r} vs {aligned['word']!r}")
                            span = spans.get(tool+"Opacity1")
                            half = opacity_half(graph[span[0]:span[1]]) if span else 0
                            target = math.floor(float(aligned["start"])*rate + .5)
                            end_word = math.ceil(float(aligned["end"])*rate)
                            offsets[tool] = (target, half, end_word, word, aligned)
                        first_target = min(x[0] for x in offsets.values())
                        last_target = max(x[0] for x in offsets.values())
                        earliest = selected[-1]["last_target"] + 1 if selected else 0
                        if earliest > first_target:
                            raise ValueError(
                                f"Alignment for caption {len(selected)+1} ({words[0][1]!r}) starts "
                                f"at frame {first_target}, before caption {len(selected)} has finished "
                                f"its word onsets (frame {earliest-1}). Review the caption text and "
                                "audio around this boundary. No corrected project was published.")
                        lead = 0 if words[0][0]+"Opacity1" not in spans else 2
                        new_start = max(earliest, first_target-lead)
                        selected.append(dict(clip=clip, element=element, prefix=prefix, header=header,
                                             graph=graph, spans=spans, offsets=offsets, old_start=old_start,
                                             old_length=old_length, start=new_start, last_target=last_target,
                                             rate=rate, repairs=repairs, shared=shared))
                    next_original_start = int(clips[count].findtext("Start")) if len(clips) > count else None
                    for i, item in enumerate(selected):
                        next_item = selected[i+1] if i+1 < len(selected) else None
                        boundary = next_item["start"] if next_item else next_original_start
                        old_end = item["old_start"]+item["old_length"]
                        original_boundary = next_item["old_start"] if next_item else next_original_start
                        trailing_gap = original_boundary is None or original_boundary > old_end+2
                        if trailing_gap:
                            aligned_end = max(x[2] for x in item["offsets"].values())
                            desired_end = max(item["last_target"]+3, aligned_end+2)
                            end = min(boundary, desired_end) if boundary is not None else desired_end
                        else:
                            end = boundary
                        if end is None or end <= item["last_target"]:
                            raise ValueError("A word would be clipped by the following caption")
                        duration = end-item["start"]
                        graph, header = item["graph"], item["header"]
                        for spline, (lo, hi) in sorted(item["spans"].items(), key=lambda entry: entry[1][0], reverse=True):
                            if item["shared"]:
                                continue
                            tool = re.match(r"Text\d+", spline)[0]
                            target, half, _, _, _ = item["offsets"][tool]
                            graph = graph[:lo] + shift_keys(graph[lo:hi], target-item["start"]-half) + graph[hi:]
                        header = re.sub(r"((?:RenderRange|GlobalRange) = \{ 0, )\d+", rf"\g<1>{duration-1}", header)
                        header = re.sub(r"(GlobalEnd = )\d+", rf"\g<1>{duration-1}", header)
                        graph = re.sub(r"(GlobalOut = Input \{ Value = )\d+", rf"\g<1>{duration-1}", graph)
                        item["element"].text = pack(item["prefix"], header, graph)
                        item["clip"].find("Start").text = str(item["start"])
                        item["clip"].find("Duration").text = str(duration)
                        for target, half, _, word, aligned in item["offsets"].values():
                            rows.append({"caption": i+1, "word": word, "aligned_sec": aligned["start"],
                                         "half_opacity_frame": item["start"] if item["shared"] else target,
                                         "shared_entrance": item["shared"], "fps": item["rate"],
                                         "score": aligned.get("score"), "restored_fade": word in item["repairs"]})
                    changed = True
                if changed:
                    data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
            zout.writestr(name, data)
        if not selected:
            raise ValueError(f"Caption track {track_name!r} not found on the active timeline")
    if diagnostics is not None:
        import csv
        with diagnostics.open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    return cursor


def verify_rendered_timing(project, alignment, sequence, track_name="SubAssist"):
    index = 0
    with zipfile.ZipFile(project) as archive:
        for entry in archive.namelist():
            if not entry.startswith("SeqContainer/") or not entry.endswith(".xml"):
                continue
            raw = archive.read(entry)
            if sequence.encode() not in raw:
                continue
            for track in ET.fromstring(raw).iter("Sm2TiTrack"):
                if track.findtext("UserDefinedName") != track_name or track.findtext("Sequence") != sequence:
                    continue
                clips = sorted((node[0] for node in track.find("Items") if len(node)),
                               key=lambda clip: int(clip.findtext("Start")))
                for clip in clips:
                    start, duration = int(clip.findtext("Start")), int(clip.findtext("Duration"))
                    _, header, graph = unpack(clip.findtext(".//CompositionBA"))
                    rate = composition_rate(header, archive, sequence)
                    splines = {m[1]: graph[m.end():block_end(graph, m.end())] for m in TOOL.finditer(graph)}
                    words = WORD.findall(graph)
                    shared = shared_entrance(graph, words)
                    entrance_index = index
                    for tool, word in words:
                        if index >= len(alignment) or norm(word) != norm(alignment[index]["word"]):
                            raise ValueError("The corrected export changed the word sequence")
                        local = opacity_half(splines[tool+"Opacity1"]) if tool+"Opacity1" in splines else 0
                        target_index = entrance_index if shared else index
                        target = math.floor(float(alignment[target_index]["start"])*rate+.5)
                        if local is None or not 0 <= local < duration or start+local != target:
                            raise ValueError(f"Could not verify the corrected frame for {word!r}")
                        index += 1
    if index != len(alignment):
        raise ValueError(f"Verified {index} of {len(alignment)} words")
    return index


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("whisperx_json", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--clips", type=int)
    parser.add_argument("--track", default="SubAssist")
    parser.add_argument("--diagnostics", type=Path)
    args = parser.parse_args()
    if args.destination.exists() or (args.clips is not None and args.clips < 1):
        parser.error("Use a new destination filename and a positive clip count")
    try:
        count = transform(args.source, json.loads(args.whisperx_json.read_text())["word_segments"],
                          args.destination, args.clips, args.track, diagnostics=args.diagnostics)
    except Exception:
        args.destination.unlink(missing_ok=True)
        raise
    print(f"Retimed {count} editable words: {args.destination}")


if __name__ == "__main__":
    main()
