#!/usr/bin/env python3
"""Process local Resolve jobs from the private SubAssist Sync queue."""
import os
from pathlib import Path
import re
import subprocess
import sys
import traceback
import zipfile

from align_project import align_project
from retime_subassist import active_sequence, transform, verify_rendered_timing

ROOT = Path(__file__).resolve().parent
QUEUE = ROOT / "queue"
JOBS = ROOT / "jobs"
EXPORTS = ROOT / "Corrected Projects"
FFMPEG = Path(os.environ.get("SUBASSIST_SYNC_FFMPEG") or
              Path.home() / "Applications/anukalp.wip SubAssist.app/Contents/MacOS/ffmpeg")


def handle(job):
    directory = JOBS / job
    source = directory / "Source.drp"
    target = EXPORTS / f"WhisperX {job}.drp"
    temporary = directory / "Corrected.drp"
    audio = directory / "Alignment.wav"
    if target.exists():
        (directory / "done.flag").touch()
        return
    if not source.is_file():
        raise FileNotFoundError(source)
    render = next((path for path in (directory / "Timeline.wav", directory / "Timeline.mp4") if path.is_file()), None)
    if render is None:
        raise FileNotFoundError("Timeline audio render is missing")
    subprocess.run([str(FFMPEG), "-hide_banner", "-loglevel", "error", "-y",
                    "-i", str(render), "-vn", "-ac", "1", "-ar", "16000",
                    "-c:a", "pcm_s16le", str(audio)], check=True)
    with zipfile.ZipFile(source) as archive:
        sequence = active_sequence(archive)
    words = align_project(source, audio, "SubAssist", "en", sequence)
    temporary.unlink(missing_ok=True)
    count = transform(source, words, temporary, sequence=sequence, diagnostics=directory / "Verification.csv")
    verify_rendered_timing(temporary, words, sequence)
    os.link(temporary, target)
    temporary.unlink()
    audio.unlink(missing_ok=True)
    render.unlink(missing_ok=True)
    source.unlink(missing_ok=True)
    print(f"{job}: published {count} words to {target}", flush=True)
    (directory / "done.flag").touch()


def main():
    os.umask(0o077)
    os.environ["TORCH_HOME"] = str(ROOT / "models")
    os.environ["NLTK_DATA"] = str(ROOT / "nltk")
    for ready in sorted(QUEUE.iterdir()):
        if ready.suffix not in {".edl", ".drp"} or not re.fullmatch(r"\d{8}-\d{6}-[a-f0-9]{8}", ready.stem):
            continue
        if os.name == "nt" and ready.suffix == ".drp":
            # Restricted Resolve Lua cannot atomically rename the marker. Do not
            # claim its direct export until ZIP headers and entry CRCs are valid.
            try:
                with zipfile.ZipFile(ready) as archive:
                    if archive.testzip() is not None:
                        continue
            except (OSError, EOFError, zipfile.BadZipFile):
                continue
        directory = JOBS / ready.stem
        directory.mkdir(exist_ok=True)
        claimed = directory / ("Ready" + ready.suffix)
        try:
            ready.rename(claimed)
        except (FileNotFoundError, PermissionError):
            continue
        try:
            (JOBS / (ready.stem+"-source.drp")).rename(directory / "Source.drp")
            for suffix in (".wav", ".mp4"):
                audio = JOBS / (ready.stem+"-audio"+suffix)
                if audio.is_file():
                    audio.rename(directory / ("Timeline"+suffix))
                    break
            if os.environ.get("SUBASSIST_SYNC_SUPERVISED") == "1":
                with (directory / "Worker.log").open("wb") as log:
                    subprocess.run([sys.executable, "-B", "-u", __file__, ready.stem],
                                   stdout=log, stderr=subprocess.STDOUT,
                                   timeout=1200, check=True)
            else:
                handle(ready.stem)
        except Exception:
            with (claimed.parent / "Error.txt").open("w") as log:
                traceback.print_exc(file=log)
                if (directory / "Worker.log").exists():
                    log.write("\nSee Worker.log in this job folder for alignment output.\n")
            (claimed.parent / "failed.flag").touch()
            traceback.print_exc()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        handle(sys.argv[1])
    else:
        main()
