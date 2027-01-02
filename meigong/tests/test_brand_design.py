"""Unit tests for M1 (BRAND_DESIGN.md CLI & validator) and M2 (7 atomic steering commands)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
MEIGONG_SCRIPTS = REPO_ROOT / "meigong" / "scripts"
if str(MEIGONG_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(MEIGONG_SCRIPTS))

import brand_design  # noqa: E402


class BrandDesignTests(unittest.TestCase):
    def setUp(self) -> None:
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)

    def test_bundled_template_passes_lint_with_zero_errors_and_zero_warnings(self) -> None:
        res = brand_design.lint_brand_design(brand_design.TEMPLATE_PATH)
        self.assertTrue(res["pass"], res["findings"])
        self.assertEqual(res["summary"]["errors"], 0, res["findings"])
        self.assertEqual(res["summary"]["warnings"], 0, res["findings"])
        self.assertGreaterEqual(res["summary"]["infos"], 4)

    def test_init_and_cli_dispatch(self) -> None:
        out_path = self.tmp / "BRAND_DESIGN.md"
        r_init = subprocess.run(
            [
                sys.executable,
                str(MEIGONG_SCRIPTS / "meigong_cli.py"),
                "design",
                "init",
                str(out_path),
                "--brand",
                "Hengli HVAC",
                "--platform",
                "amazon",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(r_init.returncode, 0, r_init.stderr)
        self.assertTrue(out_path.is_file())
        content = out_path.read_text(encoding="utf-8")
        self.assertIn('name: "Hengli HVAC"', content)
        self.assertIn('platform_primary: "amazon"', content)

        # Refuse overwrite without --force
        r_dup = subprocess.run(
            [sys.executable, str(MEIGONG_SCRIPTS / "meigong_cli.py"), "design", "init", str(out_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(r_dup.returncode, 2)

        # Lint via unified CLI
        r_lint = subprocess.run(
            [sys.executable, str(MEIGONG_SCRIPTS / "meigong_cli.py"), "design", "lint", str(out_path), "--json"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(r_lint.returncode, 0, r_lint.stderr)
        lint_data = json.loads(r_lint.stdout)
        self.assertTrue(lint_data["pass"])
        self.assertEqual(lint_data["brand"], "Hengli HVAC")

        # Prompt-block extraction via unified CLI
        r_pb = subprocess.run(
            [sys.executable, str(MEIGONG_SCRIPTS / "meigong_cli.py"), "design", "prompt-block", str(out_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(r_pb.returncode, 0, r_pb.stderr)
        self.assertIn("DESIGN SYSTEM (REQUIRED", r_pb.stdout)
        self.assertIn("Hengli HVAC", r_pb.stdout)
        self.assertIn("#B8422E", r_pb.stdout)
        self.assertNotIn(")**", r_pb.stdout)

    def test_lint_catches_broken_ref_low_contrast_prose_drift_and_chunks(self) -> None:
        bad_md = self.tmp / "bad_design.md"
        bad_md.write_text(
            """---
version: "1.0"
name: "Broken Brand"
colors:
  canvas: "#FFFFFF"
  pale_text: "#CCCCCC"
  bad_hex: "not-a-color"
typography:
  display:
    fontFamily: "Source Han Sans CN"
layout:
  max_info_chunks: 7
components:
  low_contrast_card:
    textColor: "{colors.pale_text}"
    backgroundColor: "{colors.canvas}"
  missing_ref_btn:
    textColor: "{colors.nonexistent}"
    backgroundColor: "{colors.canvas}"
---

## 1. Overview
Minimal.

## 2. Color Palette
- **Mystery Blue (`#0055FF`)** — not declared in YAML!

## 2. Color Palette
Duplicate heading!
""",
            encoding="utf-8",
        )
        res = brand_design.lint_brand_design(bad_md)
        self.assertFalse(res["pass"])
        rules = {f["rule"] for f in res["findings"]}
        self.assertIn("invalid-hex-color", rules)
        self.assertIn("broken-token-ref", rules)
        self.assertIn("wcag-contrast-fail", rules)
        self.assertIn("duplicate-section", rules)
        self.assertIn("cognitive-load-chunks", rules)
        self.assertIn("prose-token-color-drift", rules)

    def test_diff_detects_token_changes_and_contrast_regression(self) -> None:
        v1 = self.tmp / "v1.md"
        v2_ok = self.tmp / "v2_ok.md"
        v2_bad = self.tmp / "v2_bad.md"
        brand_design.init_brand_design(v1, brand="ValveCo")

        text_v1 = v1.read_text(encoding="utf-8")
        v2_ok.write_text(text_v1.replace("#B8422E", "#9E2A2B"), encoding="utf-8")
        v2_bad.write_text(text_v1.replace('ink_primary: "#181A1F"', 'ink_primary: "#E6E6E6"'), encoding="utf-8")

        diff_ok = brand_design.diff_brand_design(v1, v2_ok)
        self.assertFalse(diff_ok["regression"])
        self.assertIn("accent", diff_ok["tokens"]["colors"]["modified"])

        diff_bad = brand_design.diff_brand_design(v1, v2_bad)
        self.assertTrue(diff_bad["regression"])
        self.assertGreater(diff_bad["findings"]["delta"]["errors"], 0)

    def test_wcag_contrast_math_known_values(self) -> None:
        self.assertAlmostEqual(brand_design.contrast_ratio("#000000", "#FFFFFF"), 21.0, places=2)
        self.assertAlmostEqual(brand_design.contrast_ratio("#FFFFFF", "#FFFFFF"), 1.0, places=2)
        self.assertGreaterEqual(brand_design.contrast_ratio("#181A1F", "#F7F5F2"), 14.0)


class SteeringCommandsContractTests(unittest.TestCase):
    def test_steering_commands_reference_covers_all_seven_directives_and_guardrails(self) -> None:
        ref = REPO_ROOT / "meigong" / "references" / "steering-commands.md"
        self.assertTrue(ref.is_file())
        body = ref.read_text(encoding="utf-8")
        for directive in ("精简", "拉强对比", "排字", "换方向", "统一", "手机端", "只读评审"):
            self.assertIn(directive, body)
        for guardrail in ("The Brief Wins", "Refinement Preserves; Redesign Replaces", "分两轮", "二跳止损"):
            self.assertIn(guardrail, body)


if __name__ == "__main__":
    unittest.main()
