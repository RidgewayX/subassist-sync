import struct
import tempfile
import unittest
import zipfile
import sys
import wave
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path

from align_project import align_project, timeline_origin


class TimelineOriginTests(unittest.TestCase):
    def test_audio_is_relative_but_result_retains_timeline_origin(self):
        # A tiny array stand-in keeps this regression independent of ML packages.
        class Audio:
            def astype(self, dtype): return self
            def __truediv__(self, value): return self
            def __len__(self): return 160000
            def __getitem__(self, window):
                self.window = window
                return [0] * (window.stop - window.start)
        audio = Audio()
        def align(segments, model, metadata, samples, device, **kwargs):
            self.assertEqual(audio.window.start, 60000)  # caption at 5s, minus 1.25s
            self.assertEqual(segments[0]['start'], 0.)
            return {'word_segments': [{'word': 'hello', 'start': 1.25, 'end': 1.75}]}
        modules = {'numpy': SimpleNamespace(frombuffer=lambda *a, **kw: audio),
                   'torch': SimpleNamespace(set_num_threads=lambda n: None),
                   'whisperx': SimpleNamespace(load_align_model=lambda **kw: (None, None), align=align)}
        with tempfile.TemporaryDirectory() as temp:
            wav = Path(temp) / 'audio.wav'
            with wave.open(str(wav), 'wb') as handle:
                handle.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
                handle.writeframes(b'\0\0' * 160000)
            for origin in (0., 3600.):
                clips = [(24., (round((origin + 5) * 24), 24), ['hello'])]
                with patch.dict(sys.modules, modules), patch('align_project.tracks_from', return_value=('id', clips)), patch('align_project.timeline_origin', return_value=origin):
                    result = align_project('source', wav, 'SubAssist', 'en')
                self.assertEqual(result[0]['start'], origin + 5)
                self.assertEqual(result[0]['end'], origin + 5.5)

    def test_selected_timeline_origin_is_seconds_not_frames(self):
        for origin in (0., 3600., 123.5):
            with self.subTest(origin=origin), tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / 'source.drp'
                extents = struct.pack('<dd', origin, 93.666).hex()
                with zipfile.ZipFile(path, 'w') as archive:
                    archive.writestr('MediaPool/Master/MpFolder.xml',
                        '<invalid:namespace><Sm2Sequence DbId="other"><MediaExtents>' +
                        struct.pack('<dd', 99., 20.).hex() + '</MediaExtents></Sm2Sequence>' +
                        '<Sm2Sequence DbId="selected"><MediaExtents>' + extents +
                        '</MediaExtents></Sm2Sequence></invalid:namespace>')
                self.assertEqual(timeline_origin(path, 'selected'), origin)

    def test_missing_origin_is_not_guessed(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'source.drp'
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr('MediaPool/Master/MpFolder.xml', '<root/>')
            with self.assertRaises(ValueError):
                timeline_origin(path, 'missing')
