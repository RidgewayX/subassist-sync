"""Installer failure recovery without changing the live installation."""
import contextlib
import hashlib
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "installer"))
import windows


class Response(io.BytesIO):
    url = "https://example.test/model"


class InstallerTests(unittest.TestCase):
    def test_transient_failure_stops_after_three_attempts(self):
        config = {"model": {"path": "models/model.pth", "url": Response.url, "sha256": "invalid"}}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with patch.dict(windows.CONFIG, config), patch("windows.urllib.request.urlopen", side_effect=TimeoutError("timed out")) as request, patch("time.sleep"):
                with self.assertRaises(TimeoutError):
                    windows.asset("model", root)
                self.assertEqual(request.call_count, 3)
            self.assertFalse((root / "models/model.pth").exists())
            self.assertEqual(list(root.iterdir()), [])

    def test_retry_discards_partial_bytes_before_publishing(self):
        class Interrupted(Response):
            def read(self, size=-1):
                if self.tell():
                    raise ConnectionResetError("transfer interrupted")
                return super().read(4)
        data = b"verified model"
        config = {"model": {"path": "models/model.pth", "url": Response.url,
                            "sha256": hashlib.sha256(data).hexdigest()}}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with patch.dict(windows.CONFIG, config), patch("windows.urllib.request.urlopen", side_effect=[Interrupted(b"junk partial bytes"), Response(data)]), patch("time.sleep"):
                windows.asset("model", root)
            self.assertEqual((root / "models/model.pth").read_bytes(), data)

    def test_line_endings_do_not_trigger_repair_but_code_changes_do(self):
        self.assertTrue(hasattr(windows, "same_source"), "Source comparison must ignore CRLF conversion")
        with tempfile.TemporaryDirectory() as temporary:
            a, b = Path(temporary) / "a.py", Path(temporary) / "b.py"
            a.write_bytes(b"print('hello')\n")
            b.write_bytes(b"print('hello')\r\n")
            self.assertTrue(windows.same_source(a, b))
            b.write_bytes(b"print('changed')\r\n")
            self.assertFalse(windows.same_source(a, b))
            b.unlink()
            self.assertFalse(windows.same_source(a, b))

    def test_interrupted_model_download_retries_then_publishes_verified_bytes(self):
        data = b"verified model"
        config = {"model": {"path": "models/model.pth", "url": Response.url,
                            "sha256": hashlib.sha256(data).hexdigest()}}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with patch.dict(windows.CONFIG, config), patch("windows.urllib.request.urlopen", side_effect=[urllib.error.URLError("connection reset"), Response(data)]), patch("time.sleep"):
                windows.asset("model", root)
            self.assertEqual((root / "models/model.pth").read_bytes(), data)

    def test_failed_command_output_and_exit_code_are_saved(self):
        self.assertTrue(hasattr(windows, "logged_main"), "Setup must retain command errors")
        def fail():
            windows.run(sys.executable, "-c", "import sys; print('download stage'); print('network failed', file=sys.stderr); sys.exit(7)")
        with tempfile.TemporaryDirectory() as temporary:
            with patch.dict(os.environ, {"APPDATA": temporary}), patch("windows.main", side_effect=fail), contextlib.redirect_stdout(io.StringIO()) as console, contextlib.redirect_stderr(console):
                result = windows.logged_main()
            self.assertEqual(result, 1)
            logs = list((Path(temporary) / "SubAssist Sync/setup-logs").glob("*.log"))
            self.assertEqual(len(logs), 1)
            saved = logs[0].read_text(encoding="utf-8")
            self.assertIn("download stage", saved)
            self.assertIn("network failed", saved)
            self.assertIn("7", saved)
            self.assertIn(str(logs[0]), console.getvalue())

    def test_permanent_http_failure_does_not_retry(self):
        config = {"model": {"path": "models/model.pth", "url": Response.url, "sha256": "invalid"}}
        with tempfile.TemporaryDirectory() as temporary:
            with patch.dict(windows.CONFIG, config), patch("windows.urllib.request.urlopen", side_effect=urllib.error.HTTPError(Response.url, 404, "not found", {}, None)) as request:
                with self.assertRaises(urllib.error.HTTPError):
                    windows.asset("model", Path(temporary))
                self.assertEqual(request.call_count, 1)
            self.assertFalse((Path(temporary) / "models/model.pth").exists())

    def test_hash_failure_preserves_existing_model(self):
        config = {"model": {"path": "models/model.pth", "url": Response.url, "sha256": "invalid"}}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / "models/model.pth"
            target.parent.mkdir()
            target.write_bytes(b"old model")
            with patch.dict(windows.CONFIG, config), patch("windows.urllib.request.urlopen", return_value=Response(b"bad download")):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    windows.asset("model", root)
            self.assertEqual(target.read_bytes(), b"old model")


if __name__ == "__main__":
    unittest.main()
