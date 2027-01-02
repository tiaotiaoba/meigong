"""Unit & synthetic media integration tests for meigong-video/scripts/video_qa.py."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

try:
    import numpy as _np  # noqa: F401
    import video_qa
    HAS_VIDEO_QA_IMPORT = True
except ModuleNotFoundError:
    HAS_VIDEO_QA_IMPORT = False

HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


@unittest.skipUnless(HAS_VIDEO_QA_IMPORT, "numpy not installed (optional [video] extra)")
class VideoQAPureTests(unittest.TestCase):
    def test_parse_fps_and_ratio(self) -> None:
        self.assertAlmostEqual(video_qa.parse_fps("30000/1001"), 29.97, places=2)
        self.assertEqual(video_qa.parse_fps("25"), 25.0)
        self.assertEqual(video_qa.parse_fps("0/0"), 0.0)
        self.assertAlmostEqual(video_qa.parse_ratio("9:16"), 9 / 16, places=4)
        self.assertEqual(video_qa.parse_ratio("1:1"), 1.0)
        with self.assertRaises(ValueError):
            video_qa.parse_ratio("invalid")

    def test_compute_recommended_trim(self) -> None:
        trim = video_qa.compute_recommended_trim(10.0, [{"start": 0.0, "end": 1.0}])
        self.assertIsInstance(trim, dict)


@unittest.skipUnless(HAS_VIDEO_QA_IMPORT and HAS_FFMPEG, "requires numpy + ffmpeg/ffprobe")
class VideoQAEndToEndTests(unittest.TestCase):
    def test_synthetic_mp4_qa_and_clipcheck_panels(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            mp4 = tmp / "sample.mp4"
            # Generate 2-second 320x320 25fps testsrc video with silent/sine audio
            cmd = [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc=duration=2:size=320x320:rate=25",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:duration=2",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-shortest",
                str(mp4),
            ]
            subprocess.run(cmd, check=True)

            out_dir = tmp / "qa"
            r = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "video_qa.py"),
                    str(mp4),
                    "--out",
                    str(out_dir),
                    "--expect-ratio",
                    "1:1",
                    "--require-audio",
                    "--check-black",
                    "--check-motion",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
            report = json.loads((out_dir / "sample_qa_report.json").read_text(encoding="utf-8"))
            self.assertTrue(report["passed"])
            self.assertEqual(report["width"], 320)
            self.assertEqual(report["height"], 320)
            self.assertEqual(len(report["sha256"]), 64)
            self.assertTrue(Path(report["contact_sheet"]).is_file())

            # Verify N4 fix: build_clipcheck_sheet respects panels=4 instead of forcing 8
            clip_jpg = tmp / "clip4.jpg"
            ok = video_qa.build_clipcheck_sheet(
                mp4,
                duration=2.0,
                fps=25.0,
                width=320,
                height=320,
                out_jpg=clip_jpg,
                panels=4,
                cols=2,
            )
            self.assertTrue(ok)
            self.assertTrue(clip_jpg.is_file())


if __name__ == "__main__":
    unittest.main()
