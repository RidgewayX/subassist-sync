import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import worker
from windows_progress import STEPS, status


class ProgressTests(unittest.TestCase):
    def test_alignment_displays_current_job_caption_count(self):
        with tempfile.TemporaryDirectory() as temp:
            jobs = Path(temp)
            folder = jobs / "test-job"
            folder.mkdir()
            (folder / "analyzing.flag").touch()
            (folder / "Alignment.progress").write_text("21 70\n")
            step, title, detail = status(jobs, folder.name, 5)
            self.assertAlmostEqual(step, 1.3)
            self.assertEqual(title, "Analyzing speech")
            self.assertIn("21 of 70 captions aligned", detail)
            (folder / "synchronizing.flag").touch()
            self.assertEqual(status(jobs, folder.name, 6)[:2], (2, "Synchronizing captions"))

    def test_stages_and_completion(self):
        with tempfile.TemporaryDirectory() as temp:
            jobs = Path(temp)
            job = "20261130-120000-deadbeef"
            folder = jobs / job
            folder.mkdir()
            self.assertEqual(status(jobs, job, 0)[:2], (0, STEPS[0]))
            for step, flag in enumerate(("analyzing", "synchronizing", "creating", "done"), 1):
                (folder / f"{flag}.flag").touch()
                self.assertEqual(status(jobs, job, 0)[:2], (step, STEPS[step]))
            (jobs / f"{job}-opened.drp").touch()
            self.assertEqual(status(jobs, job, 0)[:2], (5, "Completed"))

    def test_failure_overrides_export_ready(self):
        with tempfile.TemporaryDirectory() as temp:
            jobs = Path(temp)
            job = "20261130-120000-deadbeef"
            (jobs / job).mkdir()
            (jobs / job / "done.flag").touch()
            explanation = "Resolve refused to open the corrected project."
            (jobs / f"{job}-failed-opening-{explanation.encode().hex()}.drp").touch()
            step, title, detail = status(jobs, job, 0)
            self.assertIsNone(step)
            self.assertEqual(title, "Failed")
            self.assertIn(explanation, detail)

    def test_windows_launches_progress_with_venv_pythonw(self):
        with patch.object(worker, "os", SimpleNamespace(name="nt")), patch.object(worker.sys, "executable", "/test/venv/python.exe"), patch.object(worker.subprocess, "Popen") as launch:
            worker.launch_progress("test-job")
        args = launch.call_args.args[0]
        self.assertEqual(args[0], "/test/venv/pythonw.exe")
        self.assertTrue(args[2].endswith("windows_progress.py"))
        self.assertEqual(args[-1], "test-job")
