import os
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import patch

import worker
import windows_worker


class QueueTests(unittest.TestCase):
    def test_incomplete_direct_export_waits_until_zip_is_complete(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            queue, jobs = root / "queue", root / "jobs"
            queue.mkdir(); jobs.mkdir()
            marker = queue / "20261129-123456-abcdef01.drp"
            marker.write_bytes(b"PK incomplete export")
            with patch.object(worker, "ROOT", root), patch.object(worker, "QUEUE", queue), patch.object(worker, "JOBS", jobs), patch.dict(os.environ):
                worker.main()
            self.assertTrue(marker.exists(), "Do not claim a Resolve export while it is being written")
            self.assertEqual(list(jobs.iterdir()), [])
            with zipfile.ZipFile(marker, 'w') as archive:
                archive.writestr('project.xml', '<project/>')
            (jobs / (marker.stem + '-source.drp')).write_bytes(b'source fixture')
            with patch.object(worker, "ROOT", root), patch.object(worker, "QUEUE", queue), patch.object(worker, "JOBS", jobs), patch.object(worker, 'handle') as handle:
                worker.main()
            handle.assert_called_once_with(marker.stem)
            self.assertFalse(marker.exists())
            self.assertTrue((jobs / marker.stem / 'Ready.drp').exists())

    def test_ready_lease_expires_and_old_markers_are_pruned(self):
        self.assertTrue(hasattr(windows_worker, "publish_ready"))
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            windows_worker.publish_ready(root, now=100)
            self.assertTrue((root / "worker-ready-10.flag").exists())
            windows_worker.publish_ready(root, now=120)
            self.assertTrue((root / "worker-ready-12.flag").exists())
            self.assertFalse((root / "worker-ready-10.flag").exists())
