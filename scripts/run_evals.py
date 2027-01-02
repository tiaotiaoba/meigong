"""Deterministic contract, matrix-routing, prompt-lint, and synthetic E2E QA pipeline runner.

Executes:
1. Skill spec, manifest sync, SVG XML, reviewer adapter, and repo-wide Markdown validation (validate_skills.py)
2. Skill contract assertions from evals/evals.json (required keywords + forbidden patterns)
3. Out-of-scope / safety exclusion boundary checks from evals/evals.json
4. Prompt-linter regression cases from evals/evals.json (including industrial model & comparison exemptions)
5. Visual intelligence matrix & safe-zone lookup coverage across ALL categories, materials, platforms, and tricky aliases
6. End-to-end synthetic studio pipeline (opaque white-bg -> macro -> safe-zone -> blind 3:4 -> two-phase release -> dashboard -> export)

Usage:
  python3 scripts/run_evals.py [--json]
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_ROOT = REPO_ROOT / "scripts"
MEIGONG_SCRIPTS = REPO_ROOT / "meigong" / "scripts"

for p in (SCRIPTS_ROOT, MEIGONG_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import brand_design  # noqa: E402
import export_pack  # noqa: E402
import macro_compare  # noqa: E402
import meigong_cli  # noqa: E402
import mobile_blind  # noqa: E402
import prompt_lint  # noqa: E402
import qa_dashboard  # noqa: E402
import release_check  # noqa: E402
import validate_skills  # noqa: E402
from check_image import analyze_white_bg  # noqa: E402


def run_all_evals() -> dict:
    eval_data = json.loads((REPO_ROOT / "evals" / "evals.json").read_text(encoding="utf-8"))
    results = []

    # 1. Spec validation
    spec_res = validate_skills.validate_repo(REPO_ROOT)
    results.append(
        {
            "id": "spec-validation",
            "passed": spec_res["pass"],
            "evidence": f"{spec_res['skills_count']} skills, {spec_res['error_count']} errors",
        }
    )

    # 2. Skill static contract keyword & forbidden-pattern assertions
    for case in eval_data["evals"]:
        skill_md = REPO_ROOT / case["target_skill"] / "SKILL.md"
        if not skill_md.is_file():
            results.append({"id": case["id"], "passed": False, "evidence": f"Missing {skill_md}"})
            continue
        body = skill_md.read_text(encoding="utf-8")
        missing = [kw for kw in case.get("required_keywords_in_skill", []) if kw not in body]
        forbidden = [fp for fp in case.get("forbidden_patterns_in_skill", []) if fp in body]
        results.append(
            {
                "id": case["id"],
                "passed": not missing and not forbidden,
                "evidence": "Contract OK"
                if (not missing and not forbidden)
                else f"missing={missing} forbidden={forbidden}",
            }
        )

    # 3. Out-of-scope & safety exclusion checks
    for oos in eval_data.get("out_of_scope_cases", []):
        skill_md = REPO_ROOT / oos["check_skill"] / "SKILL.md"
        body = skill_md.read_text(encoding="utf-8")
        hint = oos["required_exclusion_hint"]
        ok = hint in body
        results.append(
            {
                "id": oos["id"],
                "passed": ok,
                "evidence": f"found exclusion hint '{hint}' in {oos['check_skill']}/SKILL.md"
                if ok
                else f"missing '{hint}' in {oos['check_skill']}/SKILL.md",
            }
        )

    # 4. Prompt lint regression cases
    for pcase in eval_data["prompt_lint_cases"]:
        res = prompt_lint.lint_prompt(pcase["prompt"], mode=pcase["mode"])
        got_rules = sorted(e["rule"] for e in res["errors"])
        exp_rules = sorted(pcase["expect_rules"])
        got_warns = {w["rule"] for w in res["warnings"]}
        exp_warns = set(pcase.get("expect_warning_rules", []))
        ok = (
            (res["pass"] == pcase["expect_pass"])
            and (got_rules == exp_rules)
            and exp_warns.issubset(got_warns)
        )
        results.append(
            {
                "id": pcase["id"],
                "passed": ok,
                "evidence": f"pass={res['pass']} rules={got_rules} warns={sorted(got_warns)}",
            }
        )

    # 5. Visual intelligence matrix lookup coverage (all keys + critical aliases)
    matrix = meigong_cli.load_visual_matrix()
    matrix_fails: list[str] = []
    for section in ("categories", "materials", "platforms"):
        for key in matrix[section]:
            got_k, _ = meigong_cli.find_matrix_entry(matrix[section], key)
            if got_k != key:
                matrix_fails.append(f"{section}:{key}->{got_k}")
    alias_checks = [
        ("platforms", "taobao", "taobao_tmall"),
        ("platforms", "tmall", "taobao_tmall"),
        ("platforms", "jd", "jd_1688"),
        ("platforms", "1688", "jd_1688"),
        ("platforms", "tiktok", "tiktok_shop"),
        ("platforms", "douyin", "tiktok_shop"),
        ("platforms", "shopify", "shopify_dtc"),
        ("platforms", "xhs", "xiaohongshu"),
        ("categories", "三通", "pipe_adapter"),
        ("categories", "膨胀阀", "hvac_valve"),
    ]
    for sec, q, exp in alias_checks:
        got_k, _ = meigong_cli.find_matrix_entry(matrix[sec], q)
        if got_k != exp:
            matrix_fails.append(f"{sec}:{q} expected {exp} got {got_k}")
    results.append(
        {
            "id": "matrix-lookup-coverage",
            "passed": not matrix_fails,
            "evidence": f"checked {sum(len(matrix[s]) for s in ('categories', 'materials', 'platforms'))} keys + {len(alias_checks)} aliases"
            if not matrix_fails
            else f"failures={matrix_fails}",
        }
    )

    # 6. End-to-end synthetic studio pipeline
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        white_img = tmp / "valve_master.png"
        im = Image.new("RGB", (300, 300), "#FFFFFF")
        ImageDraw.Draw(im).rectangle((60, 75, 240, 225), fill="#B87333")
        im.save(white_img)

        wb = analyze_white_bg(im)
        wb_ok = (
            not wb["has_transparency"]
            and wb["border_white_ratio"] >= 0.99
            and wb["corners_pure_white"]
            and 0.5 <= wb["subject_max_dim_ratio"] <= 0.7
        )
        results.append(
            {
                "id": "e2e-white-bg-purity",
                "passed": wb_ok,
                "evidence": f"trans={wb['has_transparency']} border={wb['border_white_ratio']} fill={wb['subject_max_dim_ratio']}",
            }
        )

        macro_out = tmp / "macro.png"
        macro_res = macro_compare.build_macro_plate(white_img, macro_out, ref_path=white_img, zoom=2)
        vert_img = tmp / "cover_9x16.png"
        Image.new("RGB", (270, 480), "#1E2228").save(vert_img)
        sz_out = tmp / "safe.png"
        sz_res = macro_compare.build_safe_zone_overlay(vert_img, "tiktok", sz_out)
        tt_right_ok = sz_res["variant"] == "vertical" and sz_res["occlusions"][1]["box_px"][0] == round(270 * 0.94)
        results.append(
            {
                "id": "e2e-macro-and-safe-zone",
                "passed": macro_out.is_file() and sz_out.is_file() and macro_res["has_ref"] and tt_right_ok,
                "evidence": f"macro={macro_res['size']}, safe={sz_res['platform_id']}/{sz_res['variant']}",
            }
        )

        v1, v2 = tmp / "v1.png", tmp / "v2.png"
        Image.new("RGB", (300, 400), "#E6F1F8").save(v1)
        Image.new("RGB", (300, 400), "#1E2228").save(v2)
        blind_dir = tmp / "blind_3x4"
        blind_res = mobile_blind.compare([[str(v1), str(v2)]], blind_dir, [160, 240], seed=42)
        with Image.open(blind_dir / "blind-160.png") as b_im:
            b_size = b_im.size
        results.append(
            {
                "id": "e2e-mobile-blind-3x4",
                "passed": b_size == (326, 213) and len(blind_res["boards"]) == 2,
                "evidence": f"blind-160 size={b_size}",
            }
        )

        src_doc = tmp / "spec.txt"
        src_doc.write_text("length=180mm width=150mm", encoding="utf-8")
        review_doc = tmp / "review.md"
        review_doc.write_text("valve_master.png PASS", encoding="utf-8")
        manifest = tmp / "release.json"
        release_check.init_manifest(manifest, [str(white_img)])
        release_check.prep_manifest(manifest)
        mdata = release_check.load_json(manifest)
        digest = release_check.sha256_file(white_img)
        mdata["images"][0].update(
            {
                "sku": "EXV-180",
                "params": [{"field": "总长", "on_image": "180mm", "source_value": "180 mm", "source": "spec.txt#1"}],
                "ratio": {
                    "basis": "本体外廓",
                    "length_mm": 180,
                    "width_mm": 150,
                    "length_px": [60, 150, 240, 150],
                    "width_px": [150, 75, 150, 225],
                    "tolerance": 0.05,
                    "scale_group": "EXV",
                    "scale_note": "",
                },
                "review": {"reviewer": "blind-eval", "report": "review.md", "verdict": "PASS", "image_sha256": digest},
            }
        )
        release_check.save_json(manifest, mdata)
        release_check.prep_manifest(manifest)
        code, report = release_check.check_manifest(manifest)
        dash = qa_dashboard.render_dashboard(manifest)
        dash_ok = Path(dash["dashboard"]).is_file() and "EXV-180" in Path(dash["dashboard"]).read_text(encoding="utf-8")
        results.append(
            {
                "id": "e2e-release-and-dashboard",
                "passed": code == 0 and report["verdict"] == "PASS" and dash_ok,
                "evidence": f"verdict={report['verdict']}, dashboard={Path(dash['dashboard']).name}",
            }
        )

        exp_dir = tmp / "delivery"
        exp_res = export_pack.export_assets([white_img], exp_dir, ["taobao_main_1_1", "amazon_main"])
        results.append(
            {
                "id": "e2e-multi-platform-export",
                "passed": exp_res["count"] == 2 and (exp_dir / "delivery_manifest.json").is_file(),
                "evidence": f"exported={exp_res['count']} files",
            }
        )

        bd_v1 = tmp / "BRAND_DESIGN.v1.md"
        bd_v2 = tmp / "BRAND_DESIGN.v2.md"
        brand_design.init_brand_design(bd_v1, brand="TestValve", platform="taobao_tmall")
        bd_lint = brand_design.lint_brand_design(bd_v1)
        bd_v2.write_text(bd_v1.read_text(encoding="utf-8").replace("#B8422E", "#9E2A2B"), encoding="utf-8")
        bd_diff = brand_design.diff_brand_design(bd_v1, bd_v2)
        bd_pb = brand_design.extract_prompt_block(bd_v1)
        bd_ok = (
            bd_lint["pass"]
            and bd_lint["summary"]["warnings"] == 0
            and not bd_diff["regression"]
            and "accent" in bd_diff["tokens"]["colors"]["modified"]
            and "DESIGN SYSTEM (REQUIRED" in bd_pb["prompt_block"]
        )
        results.append(
            {
                "id": "e2e-brand-design-constitution",
                "passed": bd_ok,
                "evidence": f"lint_pass={bd_lint['pass']} regression={bd_diff['regression']} modified={bd_diff['tokens']['colors']['modified']}",
            }
        )

    passed = sum(1 for r in results if r["passed"])
    total = len(results)
    return {
        "pass": passed == total,
        "summary": {
            "passed": passed,
            "failed": total - passed,
            "total": total,
            "pass_rate": round(passed / max(1, total), 4),
        },
        "results": results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Meigong Skills V6.2.0 deterministic suite.")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    out = run_all_evals()
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        s = out["summary"]
        print(f"Deterministic suite: {s['passed']}/{s['total']} passed ({s['pass_rate']:.1%})")
        for r in out["results"]:
            mark = "PASS" if r["passed"] else "FAIL"
            print(f"  [{mark}] {r['id']} — {r['evidence']}")
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
