"""Comprehensive V6.1.0 test suite covering all EGM Goldfish review regressions:
B1 (SI unit casefold), B2 (alpha & per-channel white-bg + export compositing),
B3 (packaged imports), B4 (install.py auto-hydration & test exclusion),
B5 (qa_dashboard URL escaping, no-embed, non-mutation, stale UV, conflict highlight),
M1 (prompt_lint industrial terms/comparisons/no-overlay), M2 (2-item median, bounds, relative paths, short stem),
M3 (unified visual_matrix aliases & aspect-aware TikTok safe zones).
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

REPO_ROOT = Path(__file__).resolve().parents[2]
MEIGONG_SCRIPTS = REPO_ROOT / "meigong" / "scripts"
MAIN_SCRIPTS = REPO_ROOT / "meigong-main-image" / "scripts"
ROOT_SCRIPTS = REPO_ROOT / "scripts"

for p in (MEIGONG_SCRIPTS, ROOT_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import check_image  # noqa: E402
import contact_sheet  # noqa: E402
import export_pack  # noqa: E402
import install as installer  # noqa: E402
import macro_compare  # noqa: E402
import meigong_cli  # noqa: E402
import mobile_blind  # noqa: E402
import prompt_lint  # noqa: E402
import qa_dashboard  # noqa: E402
import release_check  # noqa: E402
import set_dedup  # noqa: E402
import validate_skills  # noqa: E402


class PromptLintTests(unittest.TestCase):
    def test_catches_placeholders_ui_leaks_and_ad_law(self) -> None:
        res = prompt_lint.lint_prompt(
            "请做淘宝主图，写上全网第一销量，〈主标题〉", mode="generate"
        )
        self.assertFalse(res["pass"])
        rules = {e["rule"] for e in res["errors"]}
        self.assertEqual(
            rules, {"unreplaced_placeholder", "platform_ui_leak", "ad_law_or_exaggeration"}
        )

    def test_protected_copy_passthrough_and_autofix(self) -> None:
        res = prompt_lint.lint_prompt(
            "不要阴影，无叠加字纯白底，展示 Amazon-ProX 阀门，避免淘宝水印",
            mode="white-bg",
            protected=["Amazon-ProX"],
            auto_fix=True,
        )
        self.assertIn("Amazon-ProX", res["sanitized_prompt"])
        self.assertNotIn("淘宝", res["sanitized_prompt"])
        self.assertIn("Preserve all original printed text", res["sanitized_prompt"])
        warn_rules = {w["rule"] for w in res["warnings"]}
        self.assertIn("negative_phrasing", warn_rules)
        self.assertIn("missing_native_text_preservation", warn_rules)

    def test_industrial_models_terms_and_comparisons_not_falsely_flagged(self) -> None:
        res = prompt_lint.lint_prompt(
            "产品型号 EXV-1688 电子膨胀阀，绝对压力 1.2MPa，焊接温度 <120度 且倾角 >15度，永久磁转子，文案与大字绝对零重叠。",
            mode="generate",
            auto_fix=True,
        )
        self.assertTrue(res["pass"], res["errors"])
        self.assertIn("EXV-1688", res["sanitized_prompt"])

    def test_watermark_caught_while_no_watermark_warns(self) -> None:
        leak = prompt_lint.lint_prompt("clean studio photo, watermark free", mode="generate")
        self.assertFalse(leak["pass"])
        self.assertEqual(leak["errors"][0]["words"], ["watermark"])

        neg = prompt_lint.lint_prompt("clean studio photo, no watermark", mode="generate")
        self.assertTrue(neg["pass"], neg["errors"])
        self.assertIn("negative_phrasing", {w["rule"] for w in neg["warnings"]})

    def test_edit_mode_enforces_keep_clause(self) -> None:
        bad = prompt_lint.lint_prompt("把中间产品换成新款铜阀", mode="edit")
        self.assertFalse(bad["pass"])
        self.assertEqual(bad["errors"][0]["rule"], "missing_keep_clause")

        good = prompt_lint.lint_prompt(
            "把中间产品换成新款铜阀，其余背景、文字与透视严格保持不变", mode="edit"
        )
        self.assertTrue(good["pass"])


class ReleaseAndDashboardRegressionTests(unittest.TestCase):
    def setUp(self) -> None:
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)

    def test_si_unit_case_preservation_fractions_and_exponents(self) -> None:
        # B1: mPa != MPa, mA != MA, mW != MW
        self.assertNotEqual(release_check._norm("0.5 mPa"), release_check._norm("0.5 MPa"))
        self.assertNotEqual(release_check._norm("10 mA"), release_check._norm("10 MA"))
        self.assertNotEqual(release_check._norm("5 mW"), release_check._norm("5 MW"))
        self.assertEqual(release_check._norm("0.5 Mpa"), release_check._norm("0.5 MPa"))
        self.assertEqual(release_check._norm("180 mm"), release_check._norm("180MM"))
        # Exponents and vulgar fractions
        self.assertNotEqual(release_check._norm("1.5 mm²"), release_check._norm("1.5 mm 2"))
        self.assertEqual(release_check._norm('¼" SAE'), release_check._norm('1/4" SAE'))

    def test_two_item_scale_group_spread_relative_paths_bounds_and_short_stem(self) -> None:
        img_a = self.tmp / "A.png"
        img_b = self.tmp / "B.png"
        Image.new("RGB", (300, 300), "#FFFFFF").save(img_a)
        Image.new("RGB", (300, 300), "#FFFFFF").save(img_b)
        (self.tmp / "spec.txt").write_text("ok", encoding="utf-8")
        # Deliberately omit A.png, only mention "PASS" (which contains letter "A") and B.png
        (self.tmp / "review.md").write_text("B.png PASS", encoding="utf-8")

        manifest = self.tmp / "release.json"
        release_check.init_manifest(manifest, [str(img_a), str(img_b)], relative=True)
        data = release_check.load_json(manifest)
        # Verify relative file paths written
        self.assertEqual(data["images"][0]["file"], "A.png")
        for idx, (item, lpx) in enumerate(zip(data["images"], (100, 106))):
            item["params"] = [{"field": "总长", "on_image": "100mm", "source_value": "100mm", "source": "spec.txt#1"}]
            item["ratio"].update(
                basis="本体",
                length_mm=100,
                width_mm=50,
                length_px=[10, 50, 10 + lpx, 50],
                width_px=[10, 50, 10, 50 + round(lpx / 2)],
                tolerance=0.05,
                scale_group="G1",
            )
            item["review"] = {
                "reviewer": "goldfish",
                "report": "review.md",
                "verdict": "PASS",
                "image_sha256": release_check.sha256_file(self.tmp / item["file"]),
            }
        release_check.save_json(manifest, data)
        release_check.prep_manifest(manifest, relative=True)

        # Check from a DIFFERENT cwd to verify manifest-relative UV resolution works
        r = subprocess.run(
            [sys.executable, str(MEIGONG_SCRIPTS / "release_check.py"), "check", str(manifest)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        rep = json.loads(r.stdout)
        # Both members of 2-item group with +6% spread (>5% tol) must fail
        self.assertEqual(rep["images"][0]["status"], "FAIL")
        self.assertEqual(rep["images"][1]["status"], "FAIL")
        # Short stem "A" inside "PASS" must NOT bypass review check
        self.assertTrue(any("文件名" in msg for msg in rep["images"][0]["pending"]))

        # Deleted measure image must be flagged pending
        fresh = release_check.load_json(manifest)
        meas_file = self.tmp / fresh["images"][1]["evidence"]["measure"]
        meas_file.unlink()
        _, rep2 = release_check.check_manifest(manifest)
        self.assertTrue(any("缺量线图" in msg for msg in rep2["images"][1]["pending"]))

        # Off-canvas ratio coordinates must FAIL
        fresh["images"][1]["ratio"]["length_px"] = [10, 50, 999, 50]
        release_check.save_json(manifest, fresh)
        _, rep3 = release_check.check_manifest(manifest)
        self.assertTrue(any("超出图片尺寸范围" in msg for msg in rep3["images"][1]["fails"]))

    def test_qa_dashboard_escaping_non_mutation_stale_uv_and_conflict(self) -> None:
        # Filename with '#' and quote to verify B5 URL encoding & HTML escaping
        evil_dir = self.tmp / "client's_dir"
        evil_dir.mkdir()
        img = evil_dir / "SKU#1.png"
        Image.new("RGB", (200, 200), "#FFFFFF").save(img)
        (self.tmp / "spec.txt").write_text("x", encoding="utf-8")
        (self.tmp / "review.md").write_text("SKU#1.png PASS", encoding="utf-8")

        manifest = self.tmp / "release.json"
        release_check.init_manifest(manifest, [str(img)])
        data = release_check.load_json(manifest)
        data["images"][0]["params"] = [
            {
                "field": "压力",
                "on_image": "1.2MPa",
                "source_value": "1.2MPa",
                "source": "spec.txt",
                "conflict": "手册写 1.0MPa",
                "decision": "",
            }
        ]
        data["images"][0]["params_none"] = "无"  # < 6 chars must NOT hide params table
        data["images"][0]["ratio_none"] = "非选型示意图跳过比例"
        release_check.save_json(manifest, data)
        release_check.prep_manifest(manifest)

        # Ensure render_dashboard does NOT create release-result.json
        result_file = self.tmp / "release-result.json"
        if result_file.exists():
            result_file.unlink()
        dash = qa_dashboard.render_dashboard(manifest, embed=False)
        self.assertFalse(result_file.exists())
        html_out = Path(dash["dashboard"]).read_text(encoding="utf-8")
        self.assertIn("client%27s_dir/SKU%231.png", html_out)
        self.assertNotIn("data:image/jpeg;base64,", html_out)  # thumb_src respects embed=False
        self.assertIn("row-pending", html_out)
        self.assertIn("冲突待裁定", html_out)

        # Mutate image to verify stale UV warning appears and stale UV tab is suppressed
        Image.new("RGB", (200, 200), "#112233").save(img)
        dash2 = qa_dashboard.render_dashboard(manifest, out_path=self.tmp / "d2.html", embed=False)
        html_stale = Path(dash2["dashboard"]).read_text(encoding="utf-8")
        self.assertIn("成图已变更，旧版 UV / 量线图已失效", html_stale)
        self.assertNotIn('data-stage="uv"', html_stale)


class ImageToolsV6Tests(unittest.TestCase):
    def setUp(self) -> None:
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)

    def test_white_bg_rejects_transparent_and_detects_yellow_subject(self) -> None:
        # B2: Transparent white RGBA cutout must NOT pass --white-bg
        trans = self.tmp / "trans.png"
        im_t = Image.new("RGBA", (200, 200), (255, 255, 255, 0))
        ImageDraw.Draw(im_t).rectangle((40, 40, 160, 160), fill=(120, 120, 120, 255))
        im_t.save(trans)
        r_t = subprocess.run(
            [sys.executable, str(MEIGONG_SCRIPTS / "meigong_cli.py"), "check", str(trans), "--white-bg"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(r_t.returncode, 1)
        data_t = json.loads(r_t.stdout)
        self.assertTrue(data_t["white_bg"]["has_transparency"])

        # B2: Bright yellow RGB(255,255,150) subject must be detected by max-channel diff
        im_y = Image.new("RGB", (200, 200), "#FFFFFF")
        ImageDraw.Draw(im_y).rectangle((50, 50, 150, 150), fill=(255, 255, 150))
        wb_y = check_image.analyze_white_bg(im_y)
        self.assertIsNotNone(wb_y["subject_bbox"])

        # M5: Corrupt image via unified CLI must return clean JSON + exit 1 (no traceback)
        bad = self.tmp / "corrupt.png"
        bad.write_bytes(b"not an image")
        r_bad = subprocess.run(
            [sys.executable, str(MEIGONG_SCRIPTS / "meigong_cli.py"), "check", str(bad)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(r_bad.returncode, 1)
        self.assertFalse(json.loads(r_bad.stdout)["pass"])

    def test_export_compositing_transparent_to_white_and_stem_collision(self) -> None:
        # B2: Transparent black pixels (0,0,0,0) must composite onto #FFFFFF, NOT black JPEG
        d1 = self.tmp / "in1"
        d1.mkdir()
        rgba = d1 / "hero.png"
        im = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
        ImageDraw.Draw(im).rectangle((60, 60, 140, 140), fill=(180, 100, 40, 255))
        im.save(rgba)

        jpg_same_stem = d1 / "hero.jpg"
        Image.new("RGB", (200, 200), "#FFFFFF").save(jpg_same_stem)

        out = self.tmp / "exported"
        res = export_pack.export_assets([rgba, jpg_same_stem], out, ["taobao_main_1_1"])
        self.assertEqual(res["count"], 2)
        outputs = [f["output"] for f in res["files"]]
        self.assertEqual(len(set(outputs)), 2)  # disambiguated!
        with Image.open(outputs[0]) as exported_im:
            corner = exported_im.getpixel((5, 5))
            self.assertGreaterEqual(min(corner), 250)

    def test_contact_sheet_and_crop_center_dedup(self) -> None:
        a, b = self.tmp / "sku1.png", self.tmp / "sku2.png"
        im1 = Image.new("RGB", (200, 200), "#F6F4EF")
        ImageDraw.Draw(im1).rectangle((60, 60, 140, 140), fill="#B87333")
        im1.save(a)
        im2 = Image.new("RGB", (200, 200), "#F6F4EF")
        ImageDraw.Draw(im2).ellipse((65, 65, 135, 135), fill="#1E2228")
        im2.save(b)

        sheet = contact_sheet.build_contact_sheet(self.tmp / "sheet.png", [a, b], min_px=500)
        self.assertEqual(sheet["count"], 2)
        self.assertEqual(sheet["flagged"], 2)
        dedup_full = set_dedup.analyze_pairs([a, b], threshold=0.85, crop_center=1.0)
        dedup_center = set_dedup.analyze_pairs([a, b], threshold=0.85, crop_center=0.5)
        self.assertLess(dedup_center["pairs"][0]["score"], dedup_full["pairs"][0]["score"])

    def test_mobile_blind_and_shim_3_4_and_mixed_ratio_error(self) -> None:
        v1, v2, sq = self.tmp / "v1.png", self.tmp / "v2.png", self.tmp / "sq.png"
        Image.new("RGB", (150, 200), "#112233").save(v1)
        Image.new("RGB", (150, 200), "#445566").save(v2)
        Image.new("RGB", (200, 200), "#778899").save(sq)

        out = self.tmp / "blind-3x4"
        res = mobile_blind.compare([[str(v1), str(v2)]], out, [160, 240], seed=7)
        self.assertEqual(len(res["boards"]), 2)
        with Image.open(out / "blind-160.png") as board:
            self.assertEqual(board.size, (326, 213))
        with self.assertRaises(ValueError):
            mobile_blind.compare([[str(v1), str(sq)]], self.tmp / "bad", [160], seed=7)

        # Compatibility shim in meigong-main-image/scripts/mobile_blind.py works without circular import
        r_shim = subprocess.run(
            [
                sys.executable,
                str(MAIN_SCRIPTS / "mobile_blind.py"),
                "--row",
                str(v1),
                str(v2),
                "--out",
                str(self.tmp / "blind-shim"),
                "--seed",
                "1",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(r_shim.returncode, 0, r_shim.stderr)

    def test_matrix_aliases_and_aspect_aware_safe_zones(self) -> None:
        matrix = meigong_cli.load_visual_matrix()
        # M3: Exact alias "三通" routes to pipe_adapter, NOT hvac_valve ("三通阀")
        self.assertEqual(meigong_cli.find_matrix_entry(matrix["categories"], "三通")[0], "pipe_adapter")
        self.assertEqual(meigong_cli.find_matrix_entry(matrix["platforms"], "taobao")[0], "taobao_tmall")
        self.assertEqual(meigong_cli.find_matrix_entry(matrix["platforms"], "douyin")[0], "tiktok_shop")

        # TikTok vertical 9:16 uses >=64px (~6%) right rail; square 1:1 uses default square zone
        v_img = self.tmp / "tt_vert.png"
        sq_img = self.tmp / "tt_sq.png"
        Image.new("RGB", (1080, 1920), "#1E2228").save(v_img)
        Image.new("RGB", (1000, 1000), "#FFFFFF").save(sq_img)
        res_v = macro_compare.build_safe_zone_overlay(v_img, "tiktok_shop", self.tmp / "sz_v.png")
        self.assertEqual(res_v["variant"], "vertical")
        right_rail = [o for o in res_v["occlusions"] if "Right Action Rail" in o["label"]][0]
        self.assertGreaterEqual(1080 - right_rail["box_px"][0], 64)
        self.assertLessEqual(1080 - right_rail["box_px"][0], 70)

        res_sq = macro_compare.build_safe_zone_overlay(sq_img, "tiktok", self.tmp / "sz_sq.png")
        self.assertEqual(res_sq["variant"], "default")


class PackagingAndInstallerTests(unittest.TestCase):
    def test_validate_skills_passes(self) -> None:
        res = validate_skills.validate_repo(REPO_ROOT)
        self.assertTrue(res["pass"], res["errors"])
        self.assertEqual(res["skills_count"], 8)

    def test_installer_auto_hydrates_meigong_and_excludes_tests(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "installed"
            res = installer.install_skills(
                REPO_ROOT, dest, ["meigong-sku-card"], mode="copy", dry_run=False
            )
            self.assertEqual(res["auto_added"], ["meigong"])
            self.assertEqual(res["broken_links"], [])
            self.assertTrue((dest / "meigong" / "scripts" / "meigong_cli.py").is_file())
            self.assertTrue((dest / "meigong" / "scripts" / "mobile_blind.py").is_file())
            self.assertTrue((dest / "meigong-sku-card" / "SKILL.md").is_file())
            self.assertFalse((dest / "meigong" / "tests").exists())


if __name__ == "__main__":
    unittest.main()
