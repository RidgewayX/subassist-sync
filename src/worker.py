#!/usr/bin/env python3
"""Process local Resolve jobs from the private SubAssist Sync queue."""
import os
from pathlib import Path
import re
import subprocess
import sys
import traceback
import time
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
    (directory / "analyzing.flag").touch()
    progress = directory / "Alignment.progress"
    progress_temp = directory / "Alignment.progress.tmp"

    def update_progress(aligned, total):
        progress_temp.write_text(f"{aligned} {total}\n", encoding="ascii")
        progress_temp.replace(progress)

    words = align_project(source, audio, "SubAssist", "en", sequence, on_progress=update_progress)
    (directory / "synchronizing.flag").touch()
    temporary.unlink(missing_ok=True)
    count = transform(source, words, temporary, sequence=sequence, diagnostics=directory / "Verification.csv")
    (directory / "creating.flag").touch()
    verify_rendered_timing(temporary, words, sequence)
    os.link(temporary, target)
    temporary.unlink()
    audio.unlink(missing_ok=True)
    render.unlink(missing_ok=True)
    source.unlink(missing_ok=True)
    print(f"{job}: published {count} words to {target}", flush=True)
    (directory / "done.flag").touch()


def launch_progress(job):
    if os.name == "nt":
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        subprocess.Popen([str(pythonw), "-B", str(ROOT / "windows_progress.py"), str(ROOT), job],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        subprocess.run(["/usr/bin/open", "-n", "-a", str(ROOT/"SubAssist Sync Progress.app"),
                        "--args", str(ROOT), job], check=True)


def main():
    os.umask(0o077)
    os.environ["TORCH_HOME"] = str(ROOT / "models")
    os.environ["NLTK_DATA"] = str(ROOT / "nltk")
    for ready in sorted(QUEUE.iterdir()):
        starts_progress = (sys.platform == "darwin" or os.name == "nt") and ready.name.endswith(".start.drp")
        job = ready.name.removesuffix(".start.drp") if starts_progress else ready.stem
        if ready.suffix not in {".edl", ".drp"} or not re.fullmatch(r"\d{8}-\d{6}-[a-f0-9]{8}", job):
            continue
        if ready.suffix == ".drp" and (not starts_progress or os.name == "nt"):
            # Legacy producers may write a direct export. Do not
            # claim its direct export until ZIP headers and entry CRCs are valid.
            try:
                with zipfile.ZipFile(ready) as archive:
                    if archive.testzip() is not None:
                        continue
            except (OSError, EOFError, zipfile.BadZipFile):
                continue
        directory = JOBS / job
        directory.mkdir(exist_ok=True)
        claimed = directory / ("Ready" + ready.suffix)
        try:
            ready.rename(claimed)
        except (FileNotFoundError, PermissionError):
            continue
        try:
            if starts_progress:
                launch_progress(job)
                rendered = JOBS / (job+"-rendered.drp")
                deadline = time.monotonic() + 1800
                while not rendered.is_file():
                    if any(JOBS.glob(job+"-failed-*.drp")):
                        break
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Resolve did not finish the timeline audio render.")
                    time.sleep(.35)
                if not rendered.is_file():
                    continue
            (JOBS / (job+"-source.drp")).rename(directory / "Source.drp")
            for suffix in (".wav", ".mp4"):
                audio = JOBS / (job+"-audio"+suffix)
                if audio.is_file():
                    audio.rename(directory / ("Timeline"+suffix))
                    break
            if os.environ.get("SUBASSIST_SYNC_SUPERVISED") == "1":
                with (directory / "Worker.log").open("wb") as log:
                    subprocess.run([sys.executable, "-B", "-u", __file__, job],
                                   stdout=log, stderr=subprocess.STDOUT,
                                   timeout=1200, check=True)
            else:
                handle(job)
            if starts_progress:
                rendered.unlink(missing_ok=True)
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
