"""Windows queue watcher. Run with the installed Python 3.12 environment."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import time
import traceback


@contextmanager
def runtime_lock(root):
    """OS lock released on exit/crash; also excludes installer changes."""
    import msvcrt
    root.mkdir(parents=True, exist_ok=True)
    with (root / "worker.lock").open("a+b") as lock:
        if lock.tell() == 0:
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as error:
            raise RuntimeError("A worker or installer is already running. Close it first.") from error
        try:
            yield
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def main():
    root = Path(__file__).resolve().parent
    with runtime_lock(root):
        if not (root / "installed.flag").is_file():
            raise RuntimeError("Run the Windows installer successfully before starting the worker.")
        settings = json.loads((root / "windows.json").read_text(encoding="utf-8"))
        ffmpeg = Path(settings["ffmpeg"])
        if not ffmpeg.is_file():
            raise FileNotFoundError(f"FFmpeg moved or is missing: {ffmpeg}. Run Install again.")
        os.environ["SUBASSIST_SYNC_FFMPEG"] = str(ffmpeg)
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        # Set FFmpeg before importing the shared worker's module-level constant.
        import worker
        heartbeat = root / "worker.ready"
        print("SubAssist Sync is ready. Keep this window open while correcting captions.", flush=True)
        print("Press Ctrl+C when idle to stop. Job errors are saved in jobs/<job>/Error.txt.", flush=True)
        try:
            while True:
                heartbeat.write_text(str(int(time.time())), encoding="ascii")
                worker.main()
                time.sleep(1)
        finally:
            heartbeat.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Worker stopped. Interrupted jobs are retained for diagnosis.")
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
