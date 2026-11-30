import io
import math
import struct
import zipfile
import unittest

from align_project import spoken
from retime_subassist import FPS, composition_rate, frame, opacity_half, pack, shift_keys, transform, unpack, verify_rendered_timing
from pathlib import Path
from tempfile import TemporaryDirectory


class TimingTests(unittest.TestCase):
    def test_word_motion_is_shifted_with_its_opacity(self):
        from retime_subassist import word_animation_spans
        graph = (
            '{ Text4 = TextPlus { Inputs = { Center = Input { SourceOp = "XYPath1", Source = "Value", }, '
            'StyledText = Input { Value = "word" }, } }, '
            'XYPath1 = XYPath { Inputs = { Y = Input { SourceOp = "Text4LayoutCenterXYPath1Y", Source = "Value", }, } }, '
            'Text4LayoutCenterXYPath1Y = BezierSpline { KeyFrames = { [12] = { 0.3 } } } }'
        )
        spans = word_animation_spans(graph, [("Text4", "word")])
        start, end = spans["Text4LayoutCenterXYPath1Y"]
        self.assertIn("[15] = { 0.3 }", shift_keys(graph[start:end], 3))
        with self.assertRaises(ValueError):
            word_animation_spans(graph.replace('SourceOp = "XYPath1"', 'SourceOp = "XYPath2"'), [("Text4", "word")])

    def test_static_word_group_keeps_shared_entrance(self):
        graph = '{ Text1 = TextPlus { StyledText = Input { Value = "Big" } }, Text2 = TextPlus { StyledText = Input { Value = "Pharma." } } }'
        composition = pack(b"", "Composition { FrameFormat = { Rate = 30 } }", graph)
        alignment = [
            {"word": "Big", "start": 1., "end": 1.2},
            {"word": "Pharma.", "start": 1.2, "end": 1.5},
        ]
        with TemporaryDirectory() as directory:
            source, corrected = (Path(directory) / name for name in ("Source.drp", "Corrected.drp"))
            with zipfile.ZipFile(source, "w") as archive:
                archive.writestr("SeqContainer/track.xml", f"""
                    <Sm2TiTrack><UserDefinedName>SubAssist</UserDefinedName><Sequence>selected</Sequence>
                    <Items><Element><Sm2TiVideoClip><Start>25</Start><Duration>20</Duration>
                    <CompositionBA>{composition}</CompositionBA></Sm2TiVideoClip></Element></Items></Sm2TiTrack>
                """)
            self.assertEqual(transform(source, alignment, corrected, sequence="selected"), 2)
            self.assertEqual(verify_rendered_timing(corrected, alignment, "selected"), 2)
            with zipfile.ZipFile(corrected) as archive:
                import xml.etree.ElementTree as ET
                clip = ET.fromstring(archive.read("SeqContainer/track.xml")).find(".//Sm2TiVideoClip")
                self.assertEqual(clip.findtext("Start"), "30")
                self.assertEqual(unpack(clip.findtext("CompositionBA"))[2], graph)

    def test_curves_keep_values_and_translate_handles(self):
        before = '[0] = { 0.5, RH = { 0.333333, 0.6 } }, [2] = { 1, LH = { 1.66667, 0.9 } }'
        self.assertEqual(shift_keys(before, 3),
                         '[3] = { 0.5, RH = { 3.333333, 0.6 } }, [5] = { 1, LH = { 4.66667, 0.9 } }')

    def test_entrance_can_start_before_first_comp_frame(self):
        shifted = shift_keys('[0] = { 0 }, [3] = { 1 }', -2)
        self.assertEqual(shifted, '[-2] = { 0 }, [1] = { 1 }')
        self.assertEqual(opacity_half(shifted), 1)

    def test_missing_fusion_rate_inherits_selected_timeline(self):
        with zipfile.ZipFile(io.BytesIO(), "w") as archive:
            rate = struct.pack("<dd", 30.0, 0.0).hex()
            archive.writestr("MediaPool/Master/MpFolder.xml",
                             f'<Sm2Sequence DbId="selected"><FrameRate>{rate}</FrameRate></Sm2Sequence>')
            self.assertEqual(composition_rate("FrameFormat = { GuideRatio = 1.78 }", archive, "selected"), 30)
            self.assertEqual(composition_rate("FrameFormat = { Rate = 25 }", archive, "selected"), 25)

    def test_fractional_frame_rate(self):
        self.assertEqual(frame(20.0), 480)
        self.assertTrue(math.isclose(480/FPS, 20.02))

    def test_graph_archive_round_trip(self):
        representation = (b"synthetic-prefix", "Composition { Rate = 23.976 }", "{ Text1 = TextPlus {} }")
        self.assertEqual(unpack(pack(*representation)), representation)

    def test_spoken_numerals_are_only_alignment_input(self):
        self.assertEqual(spoken("80-20"), ["eighty", "twenty"])
        self.assertEqual(spoken("20%."), ["twenty", "percent."])


if __name__ == "__main__":
    unittest.main()
