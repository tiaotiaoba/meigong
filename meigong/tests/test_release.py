"""放行检查测试；只写系统临时目录。"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import release_check as mg_release
from release_check import load_json, save_json, sha256_file


class ReleaseTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        for name, color in (("A", "#204030"), ("B", "#304020")):
            Image.new("RGB", (400, 400), color).save(self.dir / f"{name}.png")
        (self.dir / "source.txt").write_text("厂家表", encoding="utf-8")
        (self.dir / "review.md").write_text("A.png PASS\nB.png PASS", encoding="utf-8")
        self.manifest = self.dir / "release.json"
        mg_release.init_manifest(self.manifest, [str(self.dir / "A.png"), str(self.dir / "B.png")])
        data = load_json(self.manifest)
        for item, length in zip(data["images"], (200, 300)):
            item["params"] = [
                {"field": "总长", "on_image": f"{length}mm", "source_value": f"{length} mm", "source": "source.txt#p1"}
            ]
            item["ratio"].update(
                basis="厂家表总长与外径", length_mm=length, width_mm=20,
                length_px=[10, 50, 10 + length, 50], width_px=[10, 50, 10, 70], scale_group="系列",
            )
            item["review"] = {
                "reviewer": "test", "report": "review.md", "verdict": "PASS",
                "image_sha256": sha256_file(Path(item["file"])),
            }
        save_json(self.manifest, data)
        mg_release.prep_manifest(self.manifest)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def change(self, fn) -> dict:
        data = load_json(self.manifest)
        fn(data["images"])
        save_json(self.manifest, data)
        return mg_release.check_manifest(self.manifest)[1]

    def test_complete_evidence_passes(self) -> None:
        code, report = mg_release.check_manifest(self.manifest)
        self.assertEqual((code, report["verdict"]), (0, "PASS"), report)

    def test_blank_manifest_is_pending(self) -> None:
        blank = self.dir / "blank.json"
        mg_release.init_manifest(blank, [str(self.dir / "A.png")])
        self.assertEqual(mg_release.check_manifest(blank)[0], 2)

    def test_wrong_parameter_fails(self) -> None:
        report = self.change(lambda im: im[0]["params"][0].update(on_image="190mm"))
        self.assertEqual(report["images"][0]["status"], "FAIL")

    def test_wrong_proportion_fails(self) -> None:
        report = self.change(lambda im: im[0]["ratio"].update(length_px=[10, 50, 130, 50]))
        self.assertEqual(report["images"][0]["status"], "FAIL")

    def test_mixed_scale_in_group_fails(self) -> None:
        report = self.change(
            lambda im: im[0]["ratio"].update(length_px=[10, 50, 310, 50], width_px=[10, 50, 10, 80])
        )
        self.assertEqual(report["verdict"], "FAIL")

    def test_missing_review_is_pending(self) -> None:
        report = self.change(lambda im: im[0]["review"].update(report=""))
        self.assertEqual(report["images"][0]["status"], "待验")

    def test_unresolved_conflict_is_pending(self) -> None:
        report = self.change(lambda im: im[0]["params"][0].update(conflict="旗舰店写 260"))
        self.assertEqual(report["images"][0]["status"], "待验")

    def test_changed_image_needs_new_review(self) -> None:
        Image.new("RGB", (400, 400), "#000000").save(self.dir / "A.png")
        report = mg_release.check_manifest(self.manifest)[1]
        self.assertEqual(report["images"][0]["status"], "待验")


if __name__ == "__main__":
    unittest.main()
