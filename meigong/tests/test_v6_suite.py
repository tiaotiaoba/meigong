"""Comprehensive V6.0 test suite covering prompt_lint, white-bg check, macro_compare,
safe-zone overlay, 3:4 mobile_blind, contact_sheet, export_pack, qa_dashboard,
meigong_cli, validate_skills, and install.py.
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

for p in (MEIGONG_SCRIPTS, MAIN_SCRIPTS, ROOT_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import check_image  # noqa: E402
import contact_sheet  # noqa: E402
import export_pack  # noqa: E402
import install as installer  # noqa: E402
import macro_compare  # noqa: E402
import mobile_blind  # noqa: E402
import prompt_lint  # noqa: E402
import qa_dashboard  # noqa: E402
import quick_board  # noqa: E402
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
            "不要阴影，无文字纯白底，展示 Amazon-ProX 阀门，避免淘宝水印",
            mode="white-bg",
            protected=["Amazon-ProX"],
            auto_fix=True,
        )
        # "淘宝" is still caught as leak, while "Amazon-ProX" is preserved verbatim
        self.assertIn("Amazon-ProX", res["sanitized_prompt"])
        self.assertNotIn("淘宝", res["sanitized_prompt"])
        self.assertIn("严禁擦除或改写", res["sanitized_prompt"])
        warn_rules = {w["rule"] for w in res["warnings"]}
        self.assertIn("negative_phrasing", warn_rules)
        self.assertIn("missing_native_text_preservation", warn_rules)

    def test_hvac_safe_terms_and_english_autofix(self) -> None:
        ok = prompt_lint.lint_prompt(
            "压力表特写，标称绝对压力 4.5MPa，第一级过滤，管长 1688mm",
            mode="generate",
        )
        self.assertTrue(ok["pass"], ok)

        en = prompt_lint.lint_prompt(
            "Pure white #FFFFFF studio shot, no text overlay on product.",
            mode="white-bg",
            auto_fix=True,
        )
        self.assertTrue(en["pass"], en)
        self.assertIn("Preserve all original printed text", en["sanitized_prompt"])

    def test_edit_mode_enforces_keep_clause(self) -> None:
        bad = prompt_lint.lint_prompt("把中间产品换成新款铜阀", mode="edit")
        self.assertFalse(bad["pass"])
        self.assertEqual(bad["errors"][0]["rule"], "missing_keep_clause")

        good = prompt_lint.lint_prompt(
            "把中间产品换成新款铜阀，其余背景、文字与透视严格保持不变", mode="edit"
        )
        self.assertTrue(good["pass"])


class ImageToolsV6Tests(unittest.TestCase):
    def setUp(self) -> None:
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)

    def test_white_bg_purity_and_gray_border_rejection(self) -> None:
        clean = self.tmp / "clean.png"
        im = Image.new("RGB", (200, 200), "#FFFFFF")
        ImageDraw.Draw(im).rectangle((30, 30, 170, 170), fill="#8B4513")
        im.save(clean)
        wb = check_image.analyze_white_bg(im)
        self.assertGreaterEqual(wb["border_white_ratio"], 0.99)
        self.assertTrue(wb["corners_pure_white"])
        self.assertAlmostEqual(wb["subject_max_dim_ratio"], 0.7, places=1)

        dirty = self.tmp / "dirty.png"
        im_dirty = Image.new("RGB", (200, 200), "#DCDCDC")
        ImageDraw.Draw(im_dirty).rectangle((40, 40, 160, 160), fill="#333333")
        im_dirty.save(dirty)
        r = subprocess.run(
            [sys.executable, str(MEIGONG_SCRIPTS / "check_image.py"), str(dirty), "--white-bg"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(r.returncode, 1)
        data = json.loads(r.stdout)
        self.assertFalse(data["pass"])

    def test_contact_sheet_and_crop_center_dedup(self) -> None:
        a, b = self.tmp / "sku1.png", self.tmp / "sku2.png"
        # Same outer template, different center product
        im1 = Image.new("RGB", (200, 200), "#F6F4EF")
        ImageDraw.Draw(im1).rectangle((60, 60, 140, 140), fill="#B87333")
        im1.save(a)

        im2 = Image.new("RGB", (200, 200), "#F6F4EF")
        ImageDraw.Draw(im2).ellipse((65, 65, 135, 135), fill="#1E2228")
        im2.save(b)

        sheet = contact_sheet.build_contact_sheet(self.tmp / "sheet.png", [a, b], min_px=500)
        self.assertEqual(sheet["count"], 2)
        self.assertEqual(sheet["flagged"], 2)  # both flagged LOW_RES (<500)
        self.assertTrue((self.tmp / "sheet.csv").is_file())

        dedup_full = set_dedup.analyze_pairs([a, b], threshold=0.85, crop_center=1.0)
        dedup_center = set_dedup.analyze_pairs([a, b], threshold=0.85, crop_center=0.5)
        self.assertLess(dedup_center["pairs"][0]["score"], dedup_full["pairs"][0]["score"])

    def test_mobile_blind_supports_3_4_and_rejects_mixed_ratios(self) -> None:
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

    def test_macro_safe_zone_export_and_dashboard_cli(self) -> None:
        src = self.tmp / "master.png"
        im = Image.new("RGB", (400, 400), "#FFFFFF")
        ImageDraw.Draw(im).rectangle((80, 100, 320, 300), fill="#336699")
        im.save(src)

        macro_res = macro_compare.build_macro_plate(src, self.tmp / "macro.png", ref_path=src, zoom=2)
        self.assertTrue(Path(macro_res["output"]).is_file())

        sz_res = macro_compare.build_safe_zone_overlay(src, "tiktok", self.tmp / "safe-tt.png")
        self.assertEqual(sz_res["platform"], "tiktok")
        self.assertTrue(Path(sz_res["output"]).is_file())

        exp = export_pack.export_assets(
            [src], self.tmp / "export", ["taobao_main_1_1", "taobao_detail_pc", "amazon_aplus_std"]
        )
        self.assertEqual(exp["count"], 3)
        self.assertTrue((self.tmp / "export" / "delivery_manifest.json").is_file())

        # Release report & unified CLI recommend
        manifest = self.tmp / "rel.json"
        release_check.init_manifest(manifest, [str(src)])
        release_check.prep_manifest(manifest)
        dash = qa_dashboard.render_dashboard(manifest)
        html_text = Path(dash["dashboard"]).read_text(encoding="utf-8")
        self.assertIn("美工 V6.0 视觉验收看板", html_text)
        self.assertIn("待验", html_text)

        cli = subprocess.run(
            [
                sys.executable,
                str(MEIGONG_SCRIPTS / "meigong_cli.py"),
                "recommend",
                "--category",
                "膨胀阀",
                "--material",
                "紫铜",
                "--platform",
                "taobao_tmall",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        rec = json.loads(cli.stdout)
        self.assertEqual(rec["category"]["id"], "hvac_valve")
        self.assertEqual(rec["material"]["id"], "copper_brass")
        self.assertEqual(rec["platform"]["id"], "taobao_tmall")

    def test_quick_board_release_revise_relative_uv_and_dashboard_escape(self) -> None:
        a = self.tmp / "sku'a.png"
        b = self.tmp / "sku_b.png"
        b_v2 = self.tmp / "sku_b_v2.png"
        Image.new("RGB", (300, 300), "#B87333").save(a)
        Image.new("RGB", (300, 400), "#1E2228").save(b)
        Image.new("RGB", (300, 400), "#2E4A62").save(b_v2)

        # 1. Quick board supports mixed 1:1 and 3:4
        board_out = self.tmp / "board.jpg"
        bres = quick_board.build_board([("旧版", a), ("方案A", b)], board_out)
        self.assertEqual(bres["count"], 2)
        self.assertTrue(board_out.is_file())

        # 2. Release check with relative UV path + dashboard HTML attribute escaping (--no-embed)
        review_md = self.tmp / "review.md"
        review_md.write_text("sku'a.png PASS\nsku_b.png PASS\n", encoding="utf-8")
        m1 = self.tmp / "rel-r1.json"
        release_check.init_manifest(m1, [str(a), str(b)])
        release_check.prep_manifest(m1)
        data1 = release_check.load_json(m1)
        for item, p, sku in zip(data1["images"], (a, b), ("SKU-A", "SKU-B")):
            item["sku"] = sku
            item["params_none"] = "纯白无参数测试图"
            item["ratio_none"] = "合成方块不测长宽比"
            item["review"] = {
                "reviewer": "blind-v6",
                "report": "review.md",
                "verdict": "PASS",
                "image_sha256": release_check.sha256_file(p),
            }
            # Store relative UV path to verify _resolve fix
            ev_uv = Path(item["evidence"]["uv"])
            item["evidence"]["uv"] = ev_uv.relative_to(self.tmp).as_posix()
        release_check.save_json(m1, data1)

        code1, rep1 = release_check.check_manifest(m1)
        self.assertEqual(code1, 0, rep1)
        self.assertEqual(rep1["verdict"], "PASS")

        dash = qa_dashboard.render_dashboard(m1, out_path=self.tmp / "dash.html", embed=False)
        dash_html = Path(dash["dashboard"]).read_text(encoding="utf-8")
        self.assertIn("exportDecisions()", dash_html)
        self.assertIn("sku&#x27;a.png", dash_html)

        # 3. Incremental revise: unchanged sku'a reused, replaced sku_b requires re-review
        m2 = self.tmp / "rel-r2.json"
        rev = release_check.revise_manifest(
            m1, m2, reason="修 SKU-B 刻字", replacements=[f"SKU-B={b_v2}"]
        )
        self.assertEqual(rev["reused_count"], 1)
        self.assertEqual(rev["changed_count"], 1)
        code2, rep2 = release_check.check_manifest(m2)
        self.assertEqual(code2, 2)  # 1 PASS + 1 待验
        self.assertEqual(rep2["count"]["PASS"], 1)
        self.assertEqual(rep2["count"]["待验"], 1)


class PackagingAndInstallerTests(unittest.TestCase):
    def test_validate_skills_passes(self) -> None:
        res = validate_skills.validate_repo(REPO_ROOT)
        self.assertTrue(res["pass"], res["errors"])
        self.assertEqual(res["skills_count"], 8)

    def test_installer_copy_and_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "installed"
            dry = installer.install_skills(
                REPO_ROOT, dest, ["meigong", "meigong-sku-card"], mode="copy", dry_run=True
            )
            self.assertEqual(dry["count"], 2)
            self.assertFalse(dest.exists())

            real = installer.install_skills(
                REPO_ROOT, dest, ["all"], mode="copy", force=False, dry_run=False
            )
            self.assertEqual(real["count"], 8)
            for s in installer.ALL_SKILLS:
                self.assertTrue((dest / s / "SKILL.md").is_file())

    def test_installer_standalone_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "standalone"
            res = installer.install_skills(
                REPO_ROOT,
                dest,
                ["meigong-sku-card"],
                mode="copy",
                standalone_bundle=True,
            )
            self.assertEqual(res["count"], 1)
            self.assertTrue((dest / "meigong-sku-card" / "scripts" / "check_image.py").is_file())
            self.assertTrue((dest / "meigong-sku-card" / "scripts" / "quick_board.py").is_file())


if __name__ == "__main__":
    unittest.main()
