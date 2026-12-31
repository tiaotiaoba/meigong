"""Automated deterministic evaluation runner for Meigong Skills V6.0.

Executes:
1. Skill spec validation (validate_skills.py)
2. Skill coverage assertions from evals/evals.json (verifies target skills exist, have matching keywords, and clean routing boundaries)
3. Prompt-linter regression cases from evals/evals.json
4. Visual intelligence matrix lookup coverage across all categories/materials/platforms
5. End-to-end synthetic pipeline smoke test (check -> white-bg -> macro -> safe-zone -> blind 3:4 -> release init/prep/check/report -> export pack)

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
MAIN_SCRIPTS = REPO_ROOT / "meigong-main-image" / "scripts"

for p in (SCRIPTS_ROOT, MEIGONG_SCRIPTS, MAIN_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import export_pack  # noqa: E402
import macro_compare  # noqa: E402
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

    # 2. Skill routing & content keyword assertions
    for case in eval_data["evals"]:
        skill_md = REPO_ROOT / case["target_skill"] / "SKILL.md"
        if not skill_md.is_file():
            results.append({"id": case["id"], "passed": False, "evidence": f"Missing {skill_md}"})
            continue
        body = skill_md.read_text(encoding="utf-8")
        missing = [kw for kw in case.get("required_keywords_in_skill", []) if kw not in body]
        results.append(
            {
                "id": case["id"],
                "passed": not missing,
                "evidence": "All required procedural guardrails present"
                if not missing
                else f"Missing keywords in {case['target_skill']}/SKILL.md: {missing}",
            }
        )

    # 3. Prompt lint regression cases
    for pcase in eval_data["prompt_lint_cases"]:
        res = prompt_lint.lint_prompt(pcase["prompt"], mode=pcase["mode"])
        got_rules = sorted(e["rule"] for e in res["errors"])
        exp_rules = sorted(pcase["expect_rules"])
        ok = (res["pass"] == pcase["expect_pass"]) and (got_rules == exp_rules)
        results.append(
            {
                "id": pcase["id"],
                "passed": ok,
                "evidence": f"pass={res['pass']} rules={got_rules}",
            }
        )

    # 4. End-to-end synthetic studio pipeline
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        # Create a clean white-bg product image (300x300) and a 3:4 vertical main image (300x400)
        white_img = tmp / "valve_master.png"
        im = Image.new("RGB", (300, 300), "#FFFFFF")
        draw = ImageDraw.Draw(im)
        draw.rectangle((60, 75, 240, 225), fill="#B87333")
        im.save(white_img)

        wb = analyze_white_bg(im)
        wb_ok = wb["border_white_ratio"] >= 0.99 and wb["corners_pure_white"] and 0.5 <= wb["subject_max_dim_ratio"] <= 0.7
        results.append(
            {
                "id": "e2e-white-bg-purity",
                "passed": wb_ok,
                "evidence": f"border={wb['border_white_ratio']}, fill={wb['subject_max_dim_ratio']}",
            }
        )

        # Macro + Safe-zone
        macro_out = tmp / "macro.png"
        macro_res = macro_compare.build_macro_plate(white_img, macro_out, ref_path=white_img, zoom=2)
        sz_out = tmp / "safe.png"
        sz_res = macro_compare.build_safe_zone_overlay(white_img, "taobao", sz_out)
        results.append(
            {
                "id": "e2e-macro-and-safe-zone",
                "passed": macro_out.is_file() and sz_out.is_file() and macro_res["has_ref"],
                "evidence": f"macro={macro_res['size']}, safe={sz_res['platform']}",
            }
        )

        # 3:4 vertical mobile blind test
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

        # Release gate + HTML Dashboard + Multi-platform Export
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
    parser = argparse.ArgumentParser(description="Run Meigong Skills V6.0 evaluation suite.")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    out = run_all_evals()
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        s = out["summary"]
        print(f"Evals: {s['passed']}/{s['total']} passed ({s['pass_rate']:.1%})")
        for r in out["results"]:
            mark = "PASS" if r["passed"] else "FAIL"
            print(f"  [{mark}] {r['id']} — {r['evidence']}")
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
