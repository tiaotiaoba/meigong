"""Run with python -m unittest discover -s tests. All fixtures are tiny synthetic pixel arrays."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

TOOLS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(TOOLS))
from set_dedup import hist


class QA(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name)
        self.a = self.p / "original.png"
        self.b = self.p / "candidate.png"
        self.m = self.p / "mask.png"
        self.im = Image.new("RGBA", (4, 3), (16, 16, 16, 255))
        self.im.save(self.a)
        self.im.putpixel((1, 1), (16, 16, 16, 254))
        self.im.save(self.b)
        self.mask = Image.new("L", self.im.size)
        self.mask.putpixel((1, 1), 255)
        self.mask.save(self.m)

    def check(self, expected, *args):
        r = subprocess.run(
            [sys.executable, "-X", "utf8", str(TOOLS / "check_image.py"), str(self.b), *map(str, args)],
            check=False,
            capture_output=True,
            encoding="utf-8",
        )
        self.assertEqual(r.returncode, 0 if expected else 1, r.stderr + r.stdout)
        data = json.loads(r.stdout)
        self.assertIs(data["pass"], expected)
        return data

    def test_dimensions(self):
        self.check(True, "--size", "4x3")
        self.check(False, "--size", "3x4")
        self.check(False, "--min-size", "4x4")

    def test_exif_orientation(self):
        exif = Image.Exif()
        exif[274] = 6
        self.im.save(self.b, exif=exif)
        self.check(True, "--size", "3x4")
        self.check(False, "--like", self.a)

    def test_mask_alpha_and_color(self):
        args = ["--like", self.a, "--lock-mask", self.m]
        inside = self.check(True, *args)
        self.assertEqual(inside["changed_pixels"], 1)
        self.assertEqual(inside["outside_changed_pixels"], 0)
        self.im.putpixel((2, 2), (16, 16, 17, 255))
        self.im.putpixel((0, 0), (16, 16, 16, 253))
        self.im.save(self.b)
        self.assertEqual(self.check(False, *args)["outside_changed_pixels"], 2)

    def test_invalid_masks(self):
        self.check(False, "--lock-mask", self.m)
        for mask in [
            Image.new("L", (4, 3), 128),
            Image.new("L", (4, 3), 255),
            Image.new("L", (3, 4)),
            Image.new("RGB", (4, 3)),
        ]:
            mask.save(self.m)
            self.check(False, "--like", self.a, "--lock-mask", self.m)

    def test_transparency(self):
        self.check(False, "--transparent")
        self.im.putpixel((2, 2), (0, 0, 0, 0))
        self.im.save(self.b)
        self.check(True, "--transparent")

    def test_no_overwrite(self):
        old = self.a.read_bytes()
        self.check(False, "--ref", self.a, "--side-by-side", self.a)
        self.assertEqual(old, self.a.read_bytes())
        dst = self.p / "comparison.png"
        self.check(True, "--ref", self.a, "--side-by-side", dst)
        with Image.open(dst) as im:
            im.verify()

    def test_color_bins(self):
        for color, idx in [((0, 0, 0), 0), ((128, 0, 0), 256), ((255, 255, 255), 511)]:
            self.assertEqual(int(hist(Image.new("RGB", (3, 3), color)).argmax()), idx)

    def test_invalid_image(self):
        self.b.write_bytes(b"not a picture")
        self.check(False)


if __name__ == "__main__":
    unittest.main()
