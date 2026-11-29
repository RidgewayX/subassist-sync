"""Windows portability regressions; no model downloads or Resolve project needed."""
import importlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

import worker


class WindowsTests(unittest.TestCase):
    def test_finds_standard_windows_subassist_ffmpeg(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "installer"))
        from windows import resolve_ffmpeg
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            exe = root / "Programs/anukalp.wip SubAssist/ffmpeg.exe"
            exe.parent.mkdir(parents=True)
            # Only executable validation is replaced; discovery uses real paths.
            exe.touch()
            with patch.dict(os.environ, {"LOCALAPPDATA": str(root), "SUBASSIST_SYNC_FFMPEG": ""}), patch("windows.shutil.which", return_value=None), patch("windows.run"):
                self.assertEqual(resolve_ffmpeg(None, root), exe.resolve())

    def test_tokenizer_archive_rejects_windows_traversal(self):
        installer = Path(__file__).resolve().parents[1] / "installer"
        self.assertTrue((installer / "windows.py").is_file(), "Windows installer is missing")
        sys.path.insert(0, str(installer))
        from windows import extract_tokenizer
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "bad.zip"
            with zipfile.ZipFile(archive, "w") as output:
                output.writestr("punkt_tab/..\\..\\escape.txt", "bad")
            with self.assertRaises(ValueError):
                extract_tokenizer(archive, root / "tokenizers")
            self.assertFalse((root / "escape.txt").exists())

    def test_tokenizer_archive_extracts_english(self):
        installer = Path(__file__).resolve().parents[1] / "installer"
        self.assertTrue((installer / "windows.py").is_file(), "Windows installer is missing")
        sys.path.insert(0, str(installer))
        from windows import extract_tokenizer
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "good.zip"
            with zipfile.ZipFile(archive, "w") as output:
                output.writestr("punkt_tab/english/abbrev_types.txt", "dr")
            extract_tokenizer(archive, root / "tokenizers")
            self.assertEqual((root / "tokenizers/punkt_tab/english/abbrev_types.txt").read_text(), "dr")

    def test_configured_ffmpeg_overrides_mac_bundle(self):
        with patch.dict(os.environ, {"SUBASSIST_SYNC_FFMPEG": "C:/Tools with spaces/ffmpeg.exe"}):
            importlib.reload(worker)
            self.assertEqual(str(worker.FFMPEG).replace("\\", "/"), "C:/Tools with spaces/ffmpeg.exe")
        importlib.reload(worker)

    def test_original_ffmpeg_default_is_preserved(self):
        with patch.dict(os.environ):
            os.environ.pop("SUBASSIST_SYNC_FFMPEG", None)
            importlib.reload(worker)
            self.assertEqual(worker.FFMPEG, Path.home() / "Applications/anukalp.wip SubAssist.app/Contents/MacOS/ffmpeg")

    @unittest.skipUnless(os.name == "nt", "Windows file locking")
    def test_second_worker_cannot_claim_runtime(self):
        script = Path(__file__).resolve().parents[1] / "src/windows_worker.py"
        self.assertTrue(script.is_file(), "Windows worker launcher is missing")
        from windows_worker import runtime_lock
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            code = "from pathlib import Path; from windows_worker import runtime_lock; import sys\nwith runtime_lock(Path(sys.argv[1])): pass"
            with runtime_lock(root):
                result = subprocess.run([sys.executable, "-c", code, str(root)], capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("already running", result.stderr)
            result = subprocess.run([sys.executable, "-c", code, str(root)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_partial_queue_export_is_not_claimed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "queue").mkdir()
            (root / "jobs").mkdir()
            pending = root / "queue/20261129-123456-abcdef01.pending.drp"
            pending.write_bytes(b"incomplete export")
            with patch.object(worker, "ROOT", root), patch.object(worker, "QUEUE", root / "queue"), patch.object(worker, "JOBS", root / "jobs"), patch.dict(os.environ):
                worker.main()
            self.assertTrue(pending.exists())
            self.assertEqual(list((root / "jobs").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
