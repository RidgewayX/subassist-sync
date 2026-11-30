#!/usr/bin/env python3
"""Derive spoken words from editable SubAssist captions and align them locally."""
import argparse
import html
import json
import math
import os
from pathlib import Path
import re
import struct
import wave
import zipfile
import xml.etree.ElementTree as ET

from retime_subassist import WORD, active_sequence, composition_rate, norm, unpack

SMALL = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "zero ten twenty thirty forty fifty sixty seventy eighty ninety".split()


def number(match):
    n = int(match[0])
    if n < 20:
        return SMALL[n]
    if n < 100:
        return TENS[n//10] + (" " + SMALL[n%10] if n%10 else "")
    return " ".join(SMALL[int(digit)] for digit in match[0])


def spoken(word):
    word = html.unescape(word).lower().replace("’", "'")
    word = re.sub(r"(?<=\d)-(?=\d)", " to " if word.startswith("3-5") else " ", word)
    word = re.sub(r"\d+", number, word).replace("%", " percent")
    return word.split()


def tracks_from(source, name, sequence=None):
    found = []
    with zipfile.ZipFile(source) as archive:
        sequence = sequence or active_sequence(archive)
        for entry in archive.namelist():
            if not entry.startswith("SeqContainer/") or not entry.endswith(".xml"):
                continue
            raw = archive.read(entry)
            if sequence.encode() not in raw:
                continue
            root = ET.fromstring(raw)
            for track in root.iter("Sm2TiTrack"):
                if track.findtext("UserDefinedName") != name or (sequence and track.findtext("Sequence") != sequence):
                    continue
                clips = sorted((it[0] for it in track.find("Items") if len(it) and it[0].tag == "Sm2TiVideoClip"),
                               key=lambda it: int(it.findtext("Start")))
                rows = []
                for clip in clips:
                    _, header, graph = unpack(clip.findtext(".//CompositionBA"))
                    words = [word for _, word in WORD.findall(graph)]
                    if not words:
                        raise ValueError(f"Expected editable word layers in {clip.findtext('Name')}")
                    rate = composition_rate(header, archive, sequence)
                    frames = int(clip.findtext("Start")), int(clip.findtext("Duration"))
                    rows.append((rate, frames, words))
                found.append((track.findtext("Sequence"), rows))
    if len(found) != 1:
        raise ValueError(f"Expected one matching {name!r} track, found {len(found)}. Select a project with one SubAssist caption track.")
    return found[0]


def timeline_origin(source, sequence):
    """Read the selected DRP sequence's media start in seconds.

    MediaExtents stores two little-endian doubles: start and duration. Match
    only this sequence; MediaPool XML can contain unbound namespace prefixes.
    """
    with zipfile.ZipFile(source) as archive:
        for name in archive.namelist():
            if not name.startswith("MediaPool/") or not name.endswith(".xml"):
                continue
            block = re.search(rb'<Sm2Sequence DbId="' + re.escape(sequence.encode()) +
                              rb'">.*?</Sm2Sequence>', archive.read(name), re.S)
            if block:
                extents = re.search(rb'<MediaExtents>([a-fA-F0-9]{32})</MediaExtents>', block[0])
                if extents:
                    start, duration = struct.unpack('<dd', bytes.fromhex(extents[1].decode()))
                    if math.isfinite(start) and math.isfinite(duration) and duration > 0:
                        return start
    raise ValueError("Could not read the selected timeline's audio origin from the project export.")


def align_project(source, wav, track, language, sequence=None, on_progress=None):
    import torch
    import whisperx
    sequence, clips = tracks_from(source, track, sequence)
    if on_progress is not None:
        on_progress(0, len(clips))
    origin = timeline_origin(source, sequence)
    with wave.open(str(wav)) as handle:
        if (handle.getframerate(), handle.getnchannels(), handle.getsampwidth()) != (16000, 1, 2):
            raise ValueError("Expected a mono 16 kHz 16-bit PCM WAV")
        import numpy as np
        audio = np.frombuffer(handle.readframes(handle.getnframes()), dtype="<i2").astype("float32") / 32768
    duration = len(audio) / 16000
    torch.set_num_threads(min(os.cpu_count() or 4, 6))
    model, metadata = whisperx.load_align_model(language_code=language, device="cpu")
    def align_window(first, last, context_size=1):
        words_with_times = []
        # Neighboring captions give the acoustic model context at every join.
        context_first = max(0, first - context_size)
        context_last = min(len(clips), last + context_size)
        context = clips[context_first:context_last]
        rate, (start, _), _ = context[0]
        _, (end_start, end_duration), _ = context[-1]
        left = max(0.0, start / rate - origin - 1.25)
        right = min(duration, (end_start+end_duration) / rate - origin + 2.25)
        if right <= left:
            raise ValueError(f"Captions {first+1}–{last} lie outside the rendered timeline audio.")
        offset = round(left * 16000)
        audio_slice = audio[offset:round(right*16000)]
        tokens = [token for _, _, words in context for word in words for token in spoken(word)]
        result = whisperx.align([{"start": 0., "end": len(audio_slice)/16000, "text": " ".join(tokens)}],
                                model, metadata, audio_slice, "cpu", print_progress=False)
        recognized = result["word_segments"]
        if [norm(t) for t in tokens] != [norm(w["word"]) for w in recognized]:
            raise ValueError(f"WhisperX changed the word sequence at captions {first+1}–{last}.")
        pos = 0
        for i, (_, _, words) in enumerate(context, context_first):
            for word in words:
                size = len(spoken(word))
                matches = recognized[pos:pos+size]
                pos += size
                if not first <= i < last:
                    continue
                if any("start" not in m or "end" not in m for m in matches):
                    raise ValueError(f"WhisperX could not align {word!r} in caption {i+1}.")
                words_with_times.append({
                    "word": word, "start": round(matches[0]["start"]+offset/16000+origin, 3),
                    "end": round(matches[-1]["end"]+offset/16000+origin, 3),
                    "score": round(min(m.get("score", 0.) for m in matches), 3), "clip": i+1,
                })
        return words_with_times

    def frame(word):
        return math.floor(word["start"] * clips[word["clip"] - 1][0] + .5)

    def overlaps(earlier, later):
        return earlier and later and max(map(frame, earlier)) >= min(map(frame, later))

    output = []
    stride = 7
    for first in range(0, len(clips), stride):
        last = min(first + stride, len(clips))
        batch = align_window(first, last)
        previous_count = len(clips[first - 1][2]) if first else 0
        first_count = len(clips[first][2])
        if first and overlaps(output[-previous_count:], batch[:first_count]):
            # Both captions must refer to the same occurrence of each word.
            print(f"Realigning caption boundary {first}/{first + 1} together", flush=True)
            before = output[-previous_count-len(clips[first - 2][2]):-previous_count]
            after_count = len(clips[first + 1][2]) if first + 1 < last else 0
            after = batch[first_count:first_count + after_count]
            for context_size in (1, 2, 3):
                joint = align_window(first - 1, first + 1, context_size)
                earlier, later = joint[:previous_count], joint[previous_count:]
                if not (overlaps(before, earlier) or overlaps(earlier, later) or overlaps(later, after)):
                    output[-previous_count:] = earlier
                    batch[:first_count] = later
                    break
        output.extend(batch)
        print(f"Aligned {last}/{len(clips)} captions", flush=True)
        if on_progress is not None:
            on_progress(last, len(clips))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("audio", type=Path)
    parser.add_argument("diagnostics", type=Path)
    parser.add_argument("--track", default="SubAssist")
    parser.add_argument("--language", default="en")
    args = parser.parse_args()
    words = align_project(args.source, args.audio, args.track, args.language)
    args.diagnostics.write_text(json.dumps({"word_segments": words}, indent=2))
    print(f"Aligned {len(words)} words")


if __name__ == "__main__":
    main()
