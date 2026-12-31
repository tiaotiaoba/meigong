"""Validate all Agent Skills in this repository against agentskills.io, OpenAI Codex, and Claude Plugin specs.

Checks:
1. Every skill directory has SKILL.md with valid YAML frontmatter (name matches dir, lowercase/hyphen, <=64 chars, description 1-1024 chars, under 500 lines).
2. All relative markdown links inside SKILL.md resolve to existing files (no dead links).
3. agents/openai.yaml exists with display_name, short_description, icon_small/icon_large pointing to existing SVGs, and default_prompt.
4. .claude-plugin/marketplace.json, .claude-plugin/plugin.json, and .agents/plugins/marketplace.json list valid skill directories.
5. assets/visual_matrix.json and evals/evals.json parse as valid JSON.

Usage:
  python3 scripts/validate_skills.py [--root .] [--json]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$")
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("Missing YAML frontmatter opening ---")
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        raise ValueError("Missing YAML frontmatter closing ---")

    meta: dict[str, str] = {}
    current_map: str | None = None
    for raw in lines[1:end]:
        if not raw.strip() or raw.strip().startswith("#"):
            continue
        if raw.startswith("  ") and current_map:
            k, _, v = raw.strip().partition(":")
            meta[f"{current_map}.{k.strip()}"] = v.strip().strip('"').strip("'")
            continue
        k, sep, v = raw.partition(":")
        if not sep:
            continue
        key = k.strip()
        val = v.strip().strip('"').strip("'")
        if val == "":
            current_map = key
        else:
            current_map = None
            meta[key] = val
    return meta, "\n".join(lines[end + 1 :])


def validate_repo(root: Path) -> dict:
    root = root.resolve()
    errors: list[str] = []
    warnings: list[str] = []

    skill_dirs = sorted(
        p.parent for p in root.glob("*/SKILL.md") if not p.parent.name.startswith(".")
    )
    if not skill_dirs:
        errors.append("No skill directories found at repository root")

    skill_names: set[str] = set()
    skills_report = []

    for sdir in skill_dirs:
        s_errs: list[str] = []
        s_warns: list[str] = []
        skill_md = sdir / "SKILL.md"
        text = skill_md.read_text(encoding="utf-8")
        line_count = len(text.splitlines())
        if line_count > 500:
            s_warns.append(f"SKILL.md has {line_count} lines (recommended <= 500 for progressive disclosure)")

        try:
            fm, body = parse_frontmatter(text)
        except ValueError as exc:
            s_errs.append(str(exc))
            fm, body = {}, ""

        name = fm.get("name", "")
        desc = fm.get("description", "")
        if not name:
            s_errs.append("Missing required frontmatter field: name")
        else:
            if name != sdir.name:
                s_errs.append(f"Frontmatter name '{name}' does not match directory '{sdir.name}'")
            if not NAME_RE.match(name) or "--" in name:
                s_errs.append(f"Invalid skill name '{name}' (must be lowercase alphanumeric + single hyphens)")
            if name in skill_names:
                s_errs.append(f"Duplicate skill name '{name}'")
            skill_names.add(name)

        if not desc:
            s_errs.append("Missing required frontmatter field: description")
        elif len(desc) > 1024:
            s_errs.append(f"Description length {len(desc)} exceeds 1024 character spec limit")
        elif len(desc) < 25:
            s_warns.append("Description is very short; include concrete triggers and boundaries")

        # Validate relative markdown links in SKILL.md
        for match in MD_LINK_RE.finditer(body):
            target = match.group(1).strip()
            if not target or target.startswith(("http://", "https://", "#", "mailto:")):
                continue
            rel_path = target.split("#", 1)[0]
            if not rel_path:
                continue
            resolved = (sdir / rel_path).resolve()
            if not resolved.exists():
                s_errs.append(f"Broken relative link in SKILL.md: {target}")

        # Validate agents/openai.yaml
        openai_yaml = sdir / "agents" / "openai.yaml"
        if not openai_yaml.is_file():
            s_errs.append("Missing agents/openai.yaml")
        else:
            y_text = openai_yaml.read_text(encoding="utf-8")
            for req_key in ("display_name:", "short_description:", "default_prompt:", "icon_small:", "icon_large:"):
                if req_key not in y_text:
                    s_errs.append(f"agents/openai.yaml missing field {req_key}")
            for icon_match in re.finditer(r"icon_(?:small|large):\s*[\"']?([^\"'\n]+)[\"']?", y_text):
                icon_rel = icon_match.group(1).strip()
                if not (sdir / icon_rel).is_file():
                    s_errs.append(f"agents/openai.yaml icon not found: {icon_rel}")

        for e in s_errs:
            errors.append(f"[{sdir.name}] {e}")
        for w in s_warns:
            warnings.append(f"[{sdir.name}] {w}")

        skills_report.append(
            {
                "name": sdir.name,
                "lines": line_count,
                "version": fm.get("metadata.version", ""),
                "pass": not s_errs,
                "errors": s_errs,
                "warnings": s_warns,
            }
        )

    # Validate plugin marketplace manifests
    for rel_manifest in (
        ".claude-plugin/marketplace.json",
        ".claude-plugin/plugin.json",
        ".agents/plugins/marketplace.json",
    ):
        mpath = root / rel_manifest
        if not mpath.is_file():
            errors.append(f"Missing manifest: {rel_manifest}")
            continue
        try:
            mdata = json.loads(mpath.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in {rel_manifest}: {exc}")
            continue

        listed: list[str] = []
        if "plugins" in mdata:
            for plug in mdata["plugins"]:
                listed.extend(plug.get("skills", []))
        elif "skills" in mdata:
            for entry in mdata["skills"]:
                listed.append(entry["path"] if isinstance(entry, dict) else entry)
        for sp in listed:
            if not (root / sp / "SKILL.md").is_file():
                errors.append(f"{rel_manifest} references missing skill: {sp}")

    # Validate key JSON assets
    for rel_json in ("meigong/assets/visual_matrix.json", "evals/evals.json"):
        jpath = root / rel_json
        if not jpath.is_file():
            errors.append(f"Missing JSON asset: {rel_json}")
        else:
            try:
                json.loads(jpath.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                errors.append(f"Invalid JSON in {rel_json}: {exc}")

    return {
        "pass": not errors,
        "skills_count": len(skill_dirs),
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
        "skills": skills_report,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate Meigong Agent Skills repository against open specs.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--json", action="store_true", help="Print JSON output")
    args = parser.parse_args(argv)

    res = validate_repo(args.root)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        status = "PASS" if res["pass"] else "FAIL"
        print(
            f"[{status}] Validated {res['skills_count']} skills "
            f"({res['error_count']} errors, {res['warning_count']} warnings)"
        )
        for s in res["skills"]:
            mark = "OK" if s["pass"] else "ERR"
            print(f"  [{mark}] {s['name']} (v{s['version'] or '?'}, {s['lines']} lines)")
        for e in res["errors"]:
            print(f"  ERROR: {e}")
        for w in res["warnings"]:
            print(f"  WARN:  {w}")
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
