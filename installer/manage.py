"""Install, diagnose, or disable the per-user SubAssist Sync integration."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import plistlib
import shutil
import subprocess
import sys
import tempfile
import zipfile

PAYLOAD = Path(__file__).resolve().parents[1]
CONFIG = json.loads((PAYLOAD / "config/dependencies.json").read_text())
VERSION = (PAYLOAD / "config/macos-version").read_text().strip()
LABEL = "local.subassist-sync.worker"
MENU = "SubAssist Sync - Correct Word Timing.lua"
PROGRESS_APP = "SubAssist Sync Progress.app"
PROGRESS_PROGRAM = "Contents/MacOS/SubAssistSyncProgress"
APP = Path("/Applications/DaVinci Resolve/DaVinci Resolve.app")


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def invoke(*args, check=True):
    return subprocess.run(args, check=check)


class Installation:
    def __init__(self, home, isolated=False, reuse=None):
        self.home = home
        self.isolated = isolated
        lib = home / "Library"
        self.root = lib / "Application Support/SubAssist Sync"
        self.reuse = reuse or self.root
        self.menu = lib / "Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Utility" / MENU
        self.agent = lib / "LaunchAgents" / f"{LABEL}.plist"
        self.domain = f"gui/{os.getuid()}"

    def preflight(self):
        if platform.system() != "Darwin" or platform.machine() != "arm64":
            raise ValueError("This release requires an Apple silicon Mac.")
        if sys.version_info[:2] != (3, 12):
            raise ValueError("Use the official Python 3.12 installer from python.org, then reopen this app.")
        if not APP.is_dir():
            raise ValueError("Install DaVinci Resolve in Applications first.")
        with (APP / "Contents/Info.plist").open("rb") as file:
            meta = plistlib.load(file)
        version = next((str(meta[key]) for key in ("CFBundleShortVersionString", "CFBundleVersion")
                        if key in meta), "")
        print("DaVinci Resolve version reported by its app bundle:", version or "not reported")
        if version and not version.startswith(CONFIG["tested_resolve"]):
            raise ValueError(f"Resolve {version} is outside this release's tested 21.2 family.")
        candidates = [self.home / "Applications/anukalp.wip SubAssist.app", Path("/Applications/anukalp.wip SubAssist.app")]
        self.subassist = next((p for p in candidates if (p / "Contents/MacOS/ffmpeg").is_file()), None)
        if not self.subassist and self.isolated:
            local = Path.home() / "Applications/anukalp.wip SubAssist.app"
            if (local / "Contents/MacOS/ffmpeg").is_file():
                self.subassist = local
        if not self.subassist:
            raise ValueError("Install anukalp.wip SubAssist v0.1.8 or v0.1.9 from its publisher first.")
        with (self.subassist / "Contents/Info.plist").open("rb") as metadata:
            sub_version = plistlib.load(metadata).get("CFBundleShortVersionString")
        print(f"SubAssist {sub_version}")
        if sub_version not in CONFIG["supported_subassist"]:
            raise ValueError(f"SubAssist {sub_version} is outside this release's supported 0.1.8 and 0.1.9 builds.")
        # The preserved worker resolves FFmpeg at the publisher's per-user location.
        if not self.isolated and self.subassist != candidates[0]:
            raise ValueError("Use the publisher's standard per-user SubAssist installation in ~/Applications.")
        invoke(str(self.subassist / "Contents/MacOS/ffmpeg"), "-version")

    def plist(self):
        root = self.root
        return {"Label": LABEL, "ProgramArguments": [str(root/"venv/bin/python"), "-B", "-u", str(root/"worker.py")],
                "QueueDirectories": [str(root/"queue")], "RunAtLoad": True, "ProcessType": "Background",
                "StandardOutPath": str(root/"Worker.log"), "StandardErrorPath": str(root/"Worker.log")}

    def loaded(self):
        return self.isolated or subprocess.run(["/bin/launchctl", "print", self.domain+"/"+LABEL],
                                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0

    def ensure_idle(self):
        if (self.root/"queue").is_dir() and any((self.root/"queue").iterdir()):
            raise ValueError("Wait for the queued SubAssist Sync job to finish, then retry.")
        if not self.isolated:
            job = subprocess.run(["/bin/launchctl", "print", self.domain+"/"+LABEL],
                                 stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            if any(line.strip().startswith("pid = ") for line in job.stdout.splitlines()):
                raise ValueError("Wait for the active local alignment to finish, then retry.")

    def report(self, base=None):
        base = base or self.root
        executable = base/"venv/bin/python"
        if not executable.is_file():
            raise ValueError("The isolated Python environment is missing. Choose Install or Repair.")
        model = base/CONFIG["model"]["path"]
        if not model.is_file() or sha(model) != CONFIG["model"]["sha256"]:
            raise ValueError("The English alignment model is missing or invalid. Choose Install or Repair.")
        data = base/CONFIG["tokenizer"]["path"]/"english"
        if not data.is_dir():
            raise ValueError("The English tokenizer is missing. Choose Install or Repair.")
        invoke(str(executable), "-m", "pip", "check")
        check = '''import os, sys
from importlib.metadata import version
import torch, whisperx, nltk
assert version("whisperx") == "3.8.6", version("whisperx")
from nltk.tokenize import sent_tokenize
assert len(sent_tokenize("One sentence. Another sentence.")) == 2
torch.set_num_threads(2)
model, metadata = whisperx.load_align_model("en", "cpu")
assert metadata["language"] == "en"
print("WhisperX 3.8.6, tokenizer and English alignment model are ready.")
'''
        env = dict(os.environ, TORCH_HOME=str(base/"models"), NLTK_DATA=str(base/"nltk"),
                   HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
        subprocess.run([str(executable), "-B", "-c", check], env=env, check=True)

    def diagnose(self):
        self.preflight()
        if not self.menu.is_file() or not self.agent.is_file() or not (self.root/"installed.flag").is_file():
            raise ValueError("The Resolve menu or worker registration is missing. Choose Install or Repair.")
        if not (self.root/PROGRESS_APP/PROGRESS_PROGRAM).is_file():
            raise ValueError("The progress window is missing. Choose Install or Repair.")
        if not self.loaded():
            raise ValueError("The local worker is not registered in this login session. Choose Install or Repair.")
        for source in (PAYLOAD/"src").glob("*.py"):
            if not (self.root/source.name).is_file() or sha(self.root/source.name) != sha(source):
                raise ValueError(f"Installed source differs from v{VERSION}: {source.name}")
        if sha(self.menu) != sha(PAYLOAD/"resolve"/MENU):
            raise ValueError("The installed Resolve menu script differs from this release.")
        self.report()

    def asset(self, key, stage):
        settings = CONFIG[key]
        target = stage/settings["path"]
        source = self.reuse/settings["path"] if self.reuse else None
        if key == "model" and source and source.is_file() and sha(source) == settings["sha256"]:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            return
        if key == "tokenizer" and source and (source/"english").is_dir():
            shutil.copytree(source, target)
            return
        download = stage/(key+".download")
        invoke("/usr/bin/curl", "--fail", "--silent", "--show-error", "--location",
               "--proto", "=https", "--proto-redir", "=https", "--connect-timeout", "30",
               "--max-time", "900", "--output", str(download), settings["url"])
        if sha(download) != settings["sha256"]:
            raise ValueError(f"The {key} download failed its SHA-256 check. Existing installation retained.")
        target.parent.mkdir(parents=True, exist_ok=True)
        if key == "model":
            download.replace(target)
        else:
            with zipfile.ZipFile(download) as archive:
                if any(not n.startswith("punkt_tab/") or ".." in Path(n).parts for n in archive.namelist()):
                    raise ValueError("Unexpected paths in the tokenizer archive")
                archive.extractall(target.parent)
            download.unlink()

    def configure(self, stage):
        helper = PAYLOAD/PROGRESS_APP
        if not (helper/PROGRESS_PROGRAM).is_file():
            raise ValueError("The installer is missing its progress app. Download the complete release.")
        shutil.copytree(helper, stage/PROGRESS_APP, symlinks=True)
        self.asset("model", stage)
        self.asset("tokenizer", stage)
        reused = False
        if (self.reuse/"venv/bin/python").is_file():
            try:
                invoke("/bin/cp", "-cR", str(self.reuse/"venv"), str(stage/"venv"))
                self.report(stage)
                reused = True
            except (OSError, ValueError, subprocess.CalledProcessError):
                print("Cached runtime did not pass its checks. Rebuilding from the dependency lock.", flush=True)
                shutil.rmtree(stage/"venv", ignore_errors=True)
        if not reused:
            invoke(sys.executable, "-m", "venv", str(stage/"venv"))
            invoke(str(stage/"venv/bin/python"), "-m", "pip", "install", "--disable-pip-version-check",
                   "--only-binary=:all:", "-r", str(PAYLOAD/"config/requirements.lock"))
            self.report(stage)
        for file in (PAYLOAD/"src").glob("*.py"):
            shutil.copyfile(file, stage/file.name)
        (stage/"VERSION").write_text(VERSION+"\n")
        (stage/"installed.flag").touch()

    def install(self):
        self.preflight()
        if (self.root/"installed.flag").is_file():
            installed = (self.root/"VERSION").read_text().strip() if (self.root/"VERSION").is_file() else "1.0.0"
            if installed not in {"1.0.0", "1.0.1", "1.2.0", "1.2.1", "1.2.3", VERSION}:
                raise ValueError(f"Installed version {installed} differs from this installer. Use the documented version rollback procedure.")
            try:
                if installed != VERSION:
                    raise ValueError(f"Updating from v{installed} to v{VERSION}.")
                self.diagnose()
                print(f"SubAssist Sync v{VERSION} is already installed and operational.")
                return
            except (OSError, ValueError, subprocess.CalledProcessError) as err:
                print(f"Repairing existing installation: {err}", flush=True)
        for target in (self.root.parent, self.menu.parent, self.agent.parent):
            target.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".subassist-sync-", dir=self.root.parent) as temporary:
            stage = Path(temporary)
            self.configure(stage)
            self.ensure_idle()
            self.root.mkdir(exist_ok=True)
            for folder in ("queue", "jobs", "Corrected Projects"):
                (self.root/folder).mkdir(exist_ok=True)
            planned = [(x, self.root/x.name) for x in stage.iterdir()]
            planned += [(PAYLOAD/"resolve"/MENU, self.menu), (None, self.agent)]
            backup = stage/"rollback"
            backup.mkdir()
            moved = []
            if not self.isolated and self.loaded():
                invoke("/bin/launchctl", "bootout", self.domain+"/"+LABEL)
            try:
                for index, (source, target) in enumerate(planned):
                    old = backup/str(index)
                    if target.exists():
                        target.replace(old)
                    moved.append((target, old))
                    if source is None:
                        target.write_bytes(plistlib.dumps(self.plist()))
                    elif target == self.menu:
                        shutil.copyfile(source, target)
                    else:
                        source.replace(target)
                if not self.isolated:
                    invoke("/bin/launchctl", "bootstrap", self.domain, str(self.agent))
            except BaseException:
                for target, old in reversed(moved):
                    if target.is_dir():
                        shutil.rmtree(target)
                    else:
                        target.unlink(missing_ok=True)
                    if old.exists():
                        old.replace(target)
                if self.agent.exists() and not self.isolated:
                    invoke("/bin/launchctl", "bootstrap", self.domain, str(self.agent), check=False)
                raise
        print(f"Installed SubAssist Sync v{VERSION}. Open Resolve, then Workspace → Scripts → SubAssist Sync - Correct Word Timing.")

    def uninstall(self):
        self.ensure_idle()
        if not self.isolated and self.loaded():
            invoke("/bin/launchctl", "bootout", self.domain+"/"+LABEL)
        self.menu.unlink(missing_ok=True)
        self.agent.unlink(missing_ok=True)
        (self.root/"installed.flag").unlink(missing_ok=True)
        print("SubAssist Sync is disabled. Corrected exports, diagnostics and cached dependencies are retained.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("install", "diagnose", "uninstall"))
    parser.add_argument("--isolated-home", type=Path)
    parser.add_argument("--reuse", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    home = args.isolated_home or Path.home()
    if args.isolated_home and home.resolve() == Path.home().resolve():
        parser.error("An isolated home must be separate from the current user's home")
    try:
        install = Installation(home, args.isolated_home is not None, args.reuse)
        getattr(install, args.action)()
    except (OSError, ValueError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
        print(f"SubAssist Sync: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
