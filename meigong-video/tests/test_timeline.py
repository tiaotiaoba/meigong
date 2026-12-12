"""Regression tests for straight-cut delivery checks. No media files required."""

import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_timeline import compare, timestamps


def video(frames, rate="30"):
    return {"nb_frames": str(frames), "avg_frame_rate": rate}


class TimelineTests(unittest.TestCase):
    def setUp(self):
        self.audio = {"duration": "15.733333"}
        self.clips = [video(200), video(272)]

    def run_check(self, frames=472, cues=(), stems=()):
        return compare(video(frames), self.clips, stems, cues, self.audio)

    def test_aligned_rounded_last_cue(self):
        cues = [(0, Fraction("15.734"))]
        result = self.run_check(cues=cues, stems=[("music", self.audio)])
        self.assertEqual(result["issues"], [])
        self.assertEqual(result["edit_frames"], 472)

    def test_short_export(self):
        result = self.run_check(frames=469)
        self.assertEqual(len(result["issues"]), 2)
        self.assertIn("frame count", result["issues"][0])

    def test_short_stem(self):
        issues = self.run_check(stems=[("music", {"duration": "15.5"})])["issues"]
        self.assertIn("music", issues[0])

    def test_overlap_and_overrun(self):
        self.assertEqual(len(self.run_check(cues=[(0, 2), (1, 3), (3, 16)])["issues"]), 2)

    def test_incompatible_clips(self):
        for invalid in ([], [video(472, "25")], [video(0)]):
            with self.assertRaises(ValueError):
                compare(video(472), invalid, [], [], self.audio)

    def test_srt(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "text.srt"
            p.write_text("1\n00:00:00,500 --> 00:00:01,250\nA\n", encoding="utf-8-sig")
            self.assertEqual(timestamps(p), [(Fraction(1, 2), Fraction(5, 4))])
            for text in ("", "00:00:61,000 --> 00:01:02,000", "bad --> time"):
                p.write_text(text, encoding="utf-8")
                with self.assertRaises(ValueError):
                    timestamps(p)


if __name__ == "__main__":
    unittest.main()
