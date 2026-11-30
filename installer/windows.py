"""Per-user Windows setup; the original macOS installer is intentionally separate."""
import argparse
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime
import hashlib
import http.client
import json
import os
from pathlib import Path, PurePosixPath
import platform
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.error
import urllib.request
import zipfile

PAYLOAD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PAYLOAD / "src"))
from windows_worker import runtime_lock

CONFIG = json.loads((PAYLOAD / "config/dependencies.json").read_text(encoding="utf-8"))
MENU = "SubAssist Sync - Correct Word Timing.lua"


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def same_source(installed, source):
    """Git's Windows checkout conversion is not a source-code modification."""
    return (installed.is_file() and source.is_file() and
            installed.read_bytes().replace(b"\r\n", b"\n") ==
            source.read_bytes().replace(b"\r\n", b"\n"))


def download_asset(url, destination):
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(url, timeout=60) as response, destination.open("wb") as output:
                if not response.url.startswith("https://"):
                    raise ValueError("Asset download redirected outside HTTPS")
                shutil.copyfileobj(response, output)
            return
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.IncompleteRead) as error:
            # Do not retry missing assets, authentication errors, or integrity errors.
            if isinstance(error, urllib.error.HTTPError) and error.code not in {408, 429, 500, 502, 503, 504}:
                raise
            if attempt == 3:
                raise
            print(f"Download interrupted ({error}); retrying in {attempt * 2}s ({attempt}/3).", flush=True)
            time.sleep(attempt * 2)


def extract_tokenizer(archive, parent):
    with zipfile.ZipFile(archive) as source:
        for name in source.namelist():
            parts = PurePosixPath(name).parts
            if (not name.startswith("punkt_tab/") or ".." in parts
                    or "\\" in name or ":" in name):
                raise ValueError("Unexpected path in tokenizer archive")
        source.extractall(parent)


def asset(key, root):
    settings = CONFIG[key]
    target = root / settings["path"]
    if key == "model" and target.is_file() and sha(target) == settings["sha256"]:
        return
    # Always validate the downloaded tokenizer archive, including during repair.
    with tempfile.TemporaryDirectory(dir=root, prefix="download-") as temporary:
        download = Path(temporary) / "asset"
        print(f"Downloading {key}...", flush=True)
        download_asset(settings["url"], download)
        if sha(download) != settings["sha256"]:
            raise ValueError(f"SHA-256 verification failed for {key}")
        target.parent.mkdir(parents=True, exist_ok=True)
        if key == "model":
            download.replace(target)
        else:
            extract_tokenizer(download, target.parent)


def run(*args, **kwargs):
    command = [str(arg) for arg in args]
    if "stdout" in kwargs:
        result = subprocess.run(command, stderr=subprocess.PIPE, text=True, errors="replace", **kwargs)
        if result.stderr:
            print(result.stderr, end="", flush=True)
        result.check_returncode()
        return
    # Forward pip/model errors to both the terminal and the per-attempt log.
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, errors="replace", **kwargs) as process:
        for line in process.stdout:
            print(line, end="", flush=True)
        result = process.wait()
    if result:
        raise subprocess.CalledProcessError(result, command)


def report(root):
    python = root / "venv/Scripts/python.exe"
    if not python.is_file():
        raise ValueError("Python environment is missing. Run Install.cmd.")
    model = root / CONFIG["model"]["path"]
    if not model.is_file() or sha(model) != CONFIG["model"]["sha256"]:
        raise ValueError("Alignment model is missing or invalid. Run Install.cmd.")
    run(python, "-m", "pip", "check")
    check = '''from importlib.metadata import version
import torch, whisperx
from nltk.tokenize import sent_tokenize
assert version("whisperx") == "3.8.6"
assert len(sent_tokenize("One sentence. Another sentence.")) == 2
torch.set_num_threads(2)
model, metadata = whisperx.load_align_model("en", "cpu")
assert metadata["language"] == "en"
print("English alignment model and tokenizer loaded successfully on CPU.")
'''
    env = dict(os.environ, TORCH_HOME=str(root / "models"), NLTK_DATA=str(root / "nltk"),
               HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    run(python, "-B", "-c", check, env=env)


def resolve_ffmpeg(value, root):
    if not value and (root / "windows.json").is_file():
        value = json.loads((root / "windows.json").read_text(encoding="utf-8")).get("ffmpeg")
    value = value or os.environ.get("SUBASSIST_SYNC_FFMPEG") or shutil.which("ffmpeg")
    if not value and os.environ.get("LOCALAPPDATA"):
        bundled = Path(os.environ["LOCALAPPDATA"]) / "Programs/anukalp.wip SubAssist/ffmpeg.exe"
        if bundled.is_file():
            value = str(bundled)
    if not value:
        raise ValueError('FFmpeg was not found. Run Install.cmd "C:\\path\\to\\ffmpeg.exe". See docs/WINDOWS.md.')
    executable = Path(value).expanduser().resolve()
    if not executable.is_file():
        raise ValueError(f"FFmpeg does not exist: {executable}")
    run(executable, "-version", stdout=subprocess.DEVNULL)
    return executable


def configure_worker_task(remove=False):
    script = (PAYLOAD / "installer/worker-task.ps1").read_text(encoding="utf-8")
    command = "& {\n" + script + "\n}" + (" -Remove" if remove else "")
    run("powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "diagnose", "uninstall"))
    parser.add_argument("--ffmpeg")
    parser.add_argument("--resolve", type=Path, help="Optional custom path to Resolve.exe")
    args = parser.parse_args()
    if os.name != "nt" or platform.machine().lower() not in {"amd64", "x86_64"} or struct.calcsize("P") != 8:
        raise ValueError("This Windows package targets x64 Windows 11 with 64-bit Python.")
    if sys.version_info[:2] != (3, 12):
        raise ValueError("Install 64-bit Python 3.12 from python.org (with the py launcher), then retry.")
    appdata = Path(os.environ["APPDATA"])
    root = appdata / "SubAssist Sync"
    menu = appdata / "Blackmagic Design/DaVinci Resolve/Support/Fusion/Scripts/Utility" / MENU
    with runtime_lock(root):
        if args.action == "uninstall":
            configure_worker_task(remove=True)
            menu.unlink(missing_ok=True)
            (root / "installed.flag").unlink(missing_ok=True)
            (root / "worker.ready").unlink(missing_ok=True)
            print("Integration disabled. Projects, jobs, models and Python environment retained.")
            return
        resolve = args.resolve or Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Blackmagic Design/DaVinci Resolve/Resolve.exe"
        if not resolve.is_file():
            raise ValueError("Resolve.exe not found. Install Resolve or use --resolve with its location.")
        ffmpeg = resolve_ffmpeg(args.ffmpeg, root)
        print("Original baseline: Resolve 21.2 / SubAssist 0.1.8. Other versions require a duplicate-project test.")
        if args.action == "diagnose":
            if not (root / "installed.flag").is_file() or not menu.is_file():
                raise ValueError("Integration is not installed. Run Install.cmd.")
            for source in (PAYLOAD / "src").glob("*.py"):
                installed = root / source.name
                if not same_source(installed, source):
                    raise ValueError(f"Installed source differs: {source.name}. Run Install.cmd.")
            if not same_source(menu, PAYLOAD / "resolve" / MENU):
                raise ValueError("Resolve menu differs from this package. Run Install.cmd.")
            run_progress_check(root)
            report(root)
            print("Windows runtime checks passed.")
            return
        if any((root / "queue").glob("*.drp")):
            raise ValueError("Queued jobs exist. Finish them with the worker before reinstalling.")
        # A failed repair stays disabled until rerun successfully; retain all job data.
        (root / "installed.flag").unlink(missing_ok=True)
        (root / "worker.ready").unlink(missing_ok=True)
        for directory in ("queue", "jobs", "Corrected Projects"):
            (root / directory).mkdir(exist_ok=True)
        python = root / "venv/Scripts/python.exe"
        if not python.is_file():
            print("Creating Python environment...", flush=True)
            run(sys.executable, "-m", "venv", root / "venv")
        # Build in its final location: Windows virtual environments are not relocatable.
        print("Installing Python dependencies...", flush=True)
        run(python, "-m", "pip", "install", "--disable-pip-version-check", "--only-binary=:all:",
            "-r", PAYLOAD / "config/requirements-windows.lock")
        asset("model", root)
        asset("tokenizer", root)
        print("Checking dependencies and loading the English alignment model...", flush=True)
        run_progress_check(root)
        report(root)
        for source in (PAYLOAD / "src").glob("*.py"):
            shutil.copyfile(source, root / source.name)
        (root / "windows.json").write_text(json.dumps({"ffmpeg": str(ffmpeg)}, indent=2), encoding="utf-8")
        version_file = PAYLOAD / "config/windows-version"
        shutil.copyfile(version_file if version_file.is_file() else PAYLOAD / "VERSION", root / "VERSION")
        menu.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PAYLOAD / "resolve" / MENU, menu)
        (root / "installed.flag").touch()
    configure_worker_task()
    print("Installed. Restart Resolve, then use Workspace > Scripts > SubAssist Sync.")


class Tee:
    def __init__(self, terminal, log):
        self.terminal, self.log = terminal, log

    def write(self, text):
        self.log.write(text)
        self.log.flush()
        return self.terminal.write(text)

    def flush(self):
        self.log.flush()
        self.terminal.flush()


def run_progress_check(root):
    scripts = root / "venv/Scripts"
    if not (scripts / "pythonw.exe").is_file():
        raise FileNotFoundError("Python's desktop launcher is missing. Repair the Python 3.12 installation.")
    run(scripts / "python.exe", "-c", "import tkinter; w = tkinter.Tk(); w.withdraw(); w.destroy()")


def logged_main():
    """Keep each attempt, including subprocess output and unexpected tracebacks."""
    try:
        directory = Path(os.environ["APPDATA"]) / "SubAssist Sync/setup-logs"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / (datetime.now().strftime("%Y%m%d-%H%M%S-%f") + f"-{os.getpid()}.log")
        log = path.open("x", encoding="utf-8")
    except (KeyError, OSError) as error:
        print(f"Cannot create setup log: {error}. Check APPDATA and folder permissions.", file=sys.stderr)
        return 1
    with log, redirect_stdout(Tee(sys.stdout, log)), redirect_stderr(Tee(sys.stderr, log)):
        print(f"Setup log: {path}", flush=True)
        print(f"Python: {sys.version.split()[0]} ({sys.executable})", flush=True)
        try:
            main()
        except (Exception, KeyboardInterrupt) as error:
            traceback.print_exc()
            print(f"SubAssist Sync stopped: {error or 'Cancelled'}. Full details: {path}", flush=True)
            return 130 if isinstance(error, KeyboardInterrupt) else 1
        print(f"Completed. Setup log: {path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(logged_main())
