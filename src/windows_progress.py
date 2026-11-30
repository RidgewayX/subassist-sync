"""Show Resolve and WhisperX job progress in a Windows desktop window."""
from pathlib import Path
import sys
import time

STEPS = ("Extracting audio", "Analyzing speech", "Synchronizing captions",
         "Creating corrected project", "Opening corrected timeline")

DETAILS = (
    "Resolve is rendering audio from a temporary project copy.",
    "WhisperX is aligning the words to the audio locally.",
    "Moving the existing word animation curves into sync.",
    "Verifying the editable Text+ keyframes and saving the project copy.",
    "Resolve is importing and opening the editable copy.",
)


def status(jobs, job, elapsed):
    folder = jobs / job
    if (jobs / f"{job}-opened.drp").is_file():
        return len(STEPS), "Completed", "The corrected timeline is open on Resolve’s Edit page."
    if (folder / "failed.flag").is_file():
        try:
            lines = (folder / "Error.txt").read_text(encoding="utf-8", errors="replace").splitlines()
            detail = next(line for line in reversed(lines) if line.strip())
        except (OSError, StopIteration):
            detail = "The local worker stopped."
        return None, "Failed", f"{detail}\nJob folder: {folder}"
    failure = next(jobs.glob(f"{job}-failed-*.drp"), None)
    if failure:
        stage, _, encoded = failure.stem.removeprefix(f"{job}-failed-").partition("-")
        try:
            text = bytes.fromhex(encoded).decode("utf-8", errors="replace")
        except ValueError:
            text = ""
        return None, "Failed", f"{text or ('Resolve stopped during ' + stage)}\nSee Resolve’s Workspace → Console."
    if elapsed > 3700:
        return None, "Failed", "The workflow timed out. See Resolve’s Workspace → Console and Worker-service.log."
    for step, flag in ((4, "done.flag"), (3, "creating.flag"), (2, "synchronizing.flag"), (1, "analyzing.flag")):
        if (folder / flag).is_file():
            if step == 1:
                progress = folder / "Alignment.progress"
                try:
                    aligned, total = map(int, progress.read_text(encoding="ascii").split())
                    age = max(0, int(time.time() - progress.stat().st_mtime))
                except (OSError, ValueError):
                    return step, STEPS[step], DETAILS[step]
                if 0 <= aligned <= total and total > 0:
                    return step + aligned / total, STEPS[step], (
                        f"{aligned} of {total} captions aligned. Last update {age}s ago.")
            return step, STEPS[step], DETAILS[step]
    return 0, STEPS[0], DETAILS[0]


def main(root, job):
    import tkinter as tk
    from tkinter import ttk

    window = tk.Tk()
    window.title("SubAssist Sync")
    window.resizable(False, False)
    window.attributes("-topmost", True)
    body = ttk.Frame(window, padding=18)
    body.grid()
    title = ttk.Label(body, font=("Segoe UI", 15, "bold"))
    title.grid(sticky="w")
    detail = ttk.Label(body, wraplength=415, justify="left")
    detail.grid(sticky="w", pady=(4, 10))
    progress = ttk.Progressbar(body, length=415, maximum=len(STEPS))
    progress.grid(sticky="ew", pady=(0, 8))
    rows = [ttk.Label(body) for _ in STEPS]
    for row in rows:
        row.grid(sticky="w")
    ttk.Button(body, text="Dismiss", command=window.destroy).grid(sticky="e", pady=(10, 0))
    start = time.monotonic()
    latest = 0

    def refresh():
        nonlocal latest
        step, heading, description = status(root / "jobs", job, time.monotonic() - start)
        title.configure(text=heading)
        detail.configure(text=description)
        if step is not None:
            latest = step
        progress.configure(value=latest)
        active = STEPS.index(heading) if heading in STEPS else int(latest)
        for index, (row, label) in enumerate(zip(rows, STEPS)):
            mark = "✓" if index < active else "▸" if index == active else "·"
            row.configure(text=f"{mark}  {label}")
        if heading not in {"Completed", "Failed"}:
            window.after(350, refresh)

    refresh()
    window.mainloop()


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
