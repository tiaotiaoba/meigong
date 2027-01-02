"""Validate all Agent Skills, multi-host manifests, reviewer adapters, SVG assets,
and repo-wide Markdown links / #heading anchors / GFM tables (100% Python stdlib).

Usage:
  python3 scripts/validate_skills.py [--root .] [--json]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

NAME_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
ALLOWED_FM_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
MD_LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)]+)\)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
FENCE_RE = re.compile(r"```.*?```|~~~.*?~~~", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")


def _strip_quotes(val: str) -> str:
    val = val.strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
        return val[1:-1]
    return val


def _strip_inline_comment(line: str) -> str:
    in_single = False
    in_double = False
    for i, ch in enumerate(line):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double and (i == 0 or line[i - 1].isspace()):
            return line[:i].rstrip()
    return line


def parse_simple_yaml(yaml_text: str) -> dict[str, Any]:
    """Stdlib-only YAML subset parser supporting nested dicts, lists, booleans, and > / | block scalars."""
    lines = yaml_text.splitlines()
    root: dict[str, Any] = {}
    stack: list[tuple[int, dict[str, Any]]] = [(-1, root)]
    i = 0
    while i < len(lines):
        raw = lines[i]
        stripped = _strip_inline_comment(raw).rstrip()
        if not stripped.strip():
            i += 1
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        if ":" not in stripped:
            raise ValueError(f"Invalid YAML line (missing colon): {raw!r}")
        key_part, val_part = stripped.lstrip(" ").split(":", 1)
        key = key_part.strip()
        val_raw = val_part.strip()

        while len(stack) > 1 and indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]

        if val_raw in (">", ">-", "|", "|-"):
            fold = val_raw.startswith(">")
            block_lines: list[str] = []
            i += 1
            block_indent: int | None = None
            while i < len(lines):
                bl = lines[i]
                if not bl.strip():
                    block_lines.append("")
                    i += 1
                    continue
                bi = len(bl) - len(bl.lstrip(" "))
                if bi <= indent:
                    break
                if block_indent is None:
                    block_indent = bi
                block_lines.append(bl[block_indent:].rstrip())
                i += 1
            if fold:
                parent[key] = " ".join(s.strip() for s in block_lines if s.strip())
            else:
                parent[key] = "\n".join(block_lines).strip()
            continue

        if val_raw == "":
            nested: dict[str, Any] = {}
            parent[key] = nested
            stack.append((indent, nested))
        elif val_raw.startswith("[") and val_raw.endswith("]"):
            inner = val_raw[1:-1].strip()
            parent[key] = [_strip_quotes(x) for x in inner.split(",") if x.strip()] if inner else []
        elif val_raw.lower() == "true":
            parent[key] = True
        elif val_raw.lower() == "false":
            parent[key] = False
        else:
            parent[key] = _strip_quotes(val_raw)
        i += 1
    return root


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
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
    data = parse_simple_yaml("\n".join(lines[1:end]))
    return data, "\n".join(lines[end + 1 :])


def github_slug(heading: str) -> str:
    s = heading.strip().lower()
    s = re.sub(r"`([^`]*)`", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    # Remove punctuation except hyphens, spaces, word chars (including CJK)
    s = re.sub(r"[^\w\s\-\u4e00-\u9fff]", "", s)
    s = re.sub(r"\s+", "-", s.strip())
    return s


def extract_anchors(md_path: Path) -> set[str]:
    text = FENCE_RE.sub("", md_path.read_text(encoding="utf-8", errors="replace"))
    counts: dict[str, int] = {}
    anchors: set[str] = set()
    for line in text.splitlines():
        m = HEADING_RE.match(line)
        if not m:
            continue
        base = github_slug(m.group(2))
        if not base:
            continue
        n = counts.get(base, 0)
        counts[base] = n + 1
        anchors.add(base if n == 0 else f"{base}-{n}")
    return anchors


def strip_code(md_text: str) -> str:
    # Preserve line numbers by replacing fenced lines with blank lines
    def _blank(match: re.Match) -> str:
        return "\n" * match.group(0).count("\n")

    no_fence = FENCE_RE.sub(_blank, md_text)
    return INLINE_CODE_RE.sub("", no_fence)


def check_svg(svg_path: Path, min_size: int = 48) -> list[str]:
    errs: list[str] = []
    if not svg_path.is_file():
        return [f"Missing SVG asset: {svg_path.name}"]
    try:
        root = ElementTree.parse(svg_path).getroot()
    except ElementTree.ParseError as exc:
        return [f"Invalid SVG XML ({svg_path.name}): {exc}"]
    try:
        w = float(str(root.attrib.get("width", "")).replace("px", ""))
        h = float(str(root.attrib.get("height", "")).replace("px", ""))
    except ValueError:
        return [f"SVG missing numeric width/height ({svg_path.name})"]
    if w != h or w < min_size:
        errs.append(f"SVG {svg_path.name} must be square >= {min_size}px (got {w}x{h})")
    return errs


def check_gfm_tables(md_path: Path, stripped_text: str) -> list[str]:
    errs: list[str] = []
    lines = stripped_text.splitlines()
    i = 0
    while i < len(lines) - 1:
        cur = lines[i].strip()
        nxt = lines[i + 1].strip()
        if cur.startswith("|") and cur.endswith("|") and nxt.startswith("|") and "---" in nxt:
            header_cols = len([c for c in cur.split("|")[1:-1]])
            sep_cols = len([c for c in nxt.split("|")[1:-1]])
            if header_cols != sep_cols:
                errs.append(f"{md_path.name}:{i + 1}: table header/separator column mismatch ({header_cols} vs {sep_cols})")
            j = i + 2
            while j < len(lines) and lines[j].strip().startswith("|"):
                row = lines[j].strip()
                if not row.endswith("|"):
                    errs.append(f"{md_path.name}:{j + 1}: malformed table row missing trailing '|'")
                else:
                    cols = len([c for c in row.split("|")[1:-1]])
                    if cols != header_cols:
                        errs.append(f"{md_path.name}:{j + 1}: table row column mismatch ({cols} vs {header_cols})")
                j += 1
            i = j
            continue
        i += 1
    return errs


def _iter_repo_markdown(root: Path) -> list[Path]:
    skip_dirs = {".git", "__pycache__", ".venv", "venv", "node_modules", "dist", "build", "work", "qa", "review"}
    out: list[Path] = []
    for p in sorted(root.rglob("*.md")):
        rel_parts = set(p.relative_to(root).parts[:-1])
        if rel_parts & skip_dirs:
            continue
        out.append(p)
    return out


def validate_repo(root: Path) -> dict[str, Any]:
    root = root.resolve()
    errors: list[str] = []
    warnings: list[str] = []

    # 1. Discover and validate all skills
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
            s_warns.append(f"SKILL.md has {line_count} lines (recommended <= 500)")

        try:
            fm, _body = parse_frontmatter(text)
        except ValueError as exc:
            s_errs.append(str(exc))
            fm = {}

        unknown_keys = set(fm.keys()) - ALLOWED_FM_KEYS
        if unknown_keys:
            s_errs.append(f"Unknown frontmatter keys: {sorted(unknown_keys)}")

        name = str(fm.get("name", ""))
        desc = str(fm.get("description", ""))
        compat = fm.get("compatibility")
        meta = fm.get("metadata") if isinstance(fm.get("metadata"), dict) else {}
        version = str(meta.get("version", ""))

        if not name:
            s_errs.append("Missing required frontmatter field: name")
        else:
            if name != sdir.name:
                s_errs.append(f"Frontmatter name '{name}' does not match directory '{sdir.name}'")
            if not NAME_RE.match(name) or "--" in name:
                s_errs.append(f"Invalid skill name '{name}'")
            if name in skill_names:
                s_errs.append(f"Duplicate skill name '{name}'")
            skill_names.add(name)

        if not desc:
            s_errs.append("Missing required frontmatter field: description")
        elif len(desc) > 1024:
            s_errs.append(f"Description length {len(desc)} exceeds 1024 limit")
        elif len(desc) < 25:
            s_warns.append("Description is very short (<25 chars)")

        if compat is not None and len(str(compat)) > 500:
            s_errs.append(f"Compatibility length {len(str(compat))} exceeds 500 limit")

        if version and not SEMVER_RE.match(version):
            s_errs.append(f"metadata.version '{version}' must be SemVer X.Y.Z")

        # Validate agents/openai.yaml
        openai_yaml = sdir / "agents" / "openai.yaml"
        if not openai_yaml.is_file():
            s_errs.append("Missing agents/openai.yaml")
        else:
            try:
                ydata = parse_simple_yaml(openai_yaml.read_text(encoding="utf-8"))
            except ValueError as exc:
                s_errs.append(f"agents/openai.yaml parse error: {exc}")
                ydata = {}
            iface = ydata.get("interface") if isinstance(ydata.get("interface"), dict) else {}
            for req in ("display_name", "short_description", "default_prompt", "icon_small", "icon_large", "brand_color"):
                if not iface.get(req):
                    s_errs.append(f"agents/openai.yaml missing interface.{req}")
            sd = str(iface.get("short_description", ""))
            if sd and not (25 <= len(sd) <= 64):
                s_errs.append(f"agents/openai.yaml short_description length {len(sd)} outside [25, 64]")
            for icon_key in ("icon_small", "icon_large"):
                icon_rel = str(iface.get(icon_key, ""))
                if icon_rel:
                    icon_errs = check_svg((sdir / icon_rel).resolve(), min_size=48)
                    s_errs.extend(icon_errs)

        for e in s_errs:
            errors.append(f"[{sdir.name}] {e}")
        for w in s_warns:
            warnings.append(f"[{sdir.name}] {w}")

        skills_report.append(
            {
                "name": sdir.name,
                "lines": line_count,
                "version": version,
                "pass": not s_errs,
                "errors": s_errs,
                "warnings": s_warns,
            }
        )

    # 2. Validate root & multi-host plugin manifests + cross-manifest metadata sync
    canonical_path = root / "plugin.json"
    if not canonical_path.is_file():
        errors.append("Missing canonical root plugin.json")
        canonical: dict[str, Any] = {}
    else:
        canonical = json.loads(canonical_path.read_text(encoding="utf-8"))
        for err in check_svg(root / str(canonical.get("logo", "")), min_size=48):
            errors.append(f"[plugin.json] {err}")
        openai_iface = (canonical.get("extensions") or {}).get("com.openai", {}).get("interface", {})
        for field, limit in (("displayName", 30), ("shortDescription", 30), ("developerName", 80)):
            val = str(openai_iface.get(field, ""))
            if not (0 < len(val) <= limit):
                errors.append(f"[plugin.json] extensions.com.openai.interface.{field} length {len(val)} invalid (max {limit})")

    canonical_version = str(canonical.get("version", ""))
    canonical_name = str(canonical.get("name", ""))
    if canonical_version:
        for sr in skills_report:
            if sr["version"] and sr["version"] != canonical_version:
                errors.append(f"[{sr['name']}] version {sr['version']} != plugin.json {canonical_version}")

    pyproject_path = root / "pyproject.toml"
    if pyproject_path.is_file() and canonical_version:
        py_text = pyproject_path.read_text(encoding="utf-8")
        m_ver = re.search(r'^version\s*=\s*"([^"]+)"', py_text, re.MULTILINE)
        if not m_ver or m_ver.group(1) != canonical_version:
            errors.append(f"[pyproject.toml] version drift vs plugin.json ({canonical_version})")

    for rel_manifest in (".codex-plugin/plugin.json", ".claude-plugin/plugin.json", ".plugin/plugin.json"):
        mpath = root / rel_manifest
        if not mpath.is_file():
            errors.append(f"Missing manifest: {rel_manifest}")
            continue
        mdata = json.loads(mpath.read_text(encoding="utf-8"))
        for field in ("name", "version", "description", "license"):
            if mdata.get(field) != canonical.get(field):
                errors.append(f"[{rel_manifest}] field '{field}' drifts from plugin.json")
        if rel_manifest == ".codex-plugin/plugin.json":
            expected_iface = (canonical.get("extensions") or {}).get("com.openai", {}).get("interface")
            if mdata.get("interface") != expected_iface:
                errors.append(f"[{rel_manifest}] interface drifts from plugin.json extensions.com.openai.interface")
        if rel_manifest == ".claude-plugin/plugin.json":
            listed_skills = {Path(s).name for s in mdata.get("skills", [])}
            if listed_skills != skill_names:
                errors.append(f"[{rel_manifest}] skills mismatch: {sorted(listed_skills)} != {sorted(skill_names)}")
            for adapter_rel in mdata.get("agents", []):
                if not (root / adapter_rel).is_file():
                    errors.append(f"[{rel_manifest}] missing agent adapter: {adapter_rel}")

    # Standard plugins-array marketplaces (Codex, Claude, Cursor)
    for rel_mkt in (
        ".agents/plugins/marketplace.json",
        ".claude-plugin/marketplace.json",
        ".cursor-plugin/marketplace.json",
    ):
        mpath = root / rel_mkt
        if not mpath.is_file():
            errors.append(f"Missing marketplace manifest: {rel_mkt}")
            continue
        mdata = json.loads(mpath.read_text(encoding="utf-8"))
        if mdata.get("name") != canonical_name:
            errors.append(f"[{rel_mkt}] name '{mdata.get('name')}' != '{canonical_name}'")
        plugins = mdata.get("plugins")
        if not isinstance(plugins, list) or len(plugins) != 1:
            errors.append(f"[{rel_mkt}] must contain a 'plugins' list with exactly 1 entry")
            continue
        entry = plugins[0]
        if entry.get("name") != canonical_name:
            errors.append(f"[{rel_mkt}] plugins[0].name != '{canonical_name}'")
        if (root / str(entry.get("source", ""))).resolve() != root:
            errors.append(f"[{rel_mkt}] plugins[0].source must resolve to repo root")
        if rel_mkt == ".agents/plugins/marketplace.json":
            if entry.get("policy") != {"installation": "AVAILABLE", "authentication": "ON_INSTALL"}:
                errors.append(f"[{rel_mkt}] missing standard Codex policy block")
        if rel_mkt == ".claude-plugin/marketplace.json":
            listed_skills = {Path(s).name for s in entry.get("skills", [])}
            if listed_skills != skill_names:
                errors.append(f"[{rel_mkt}] skills mismatch: {sorted(listed_skills)} != {sorted(skill_names)}")

    # 3. Validate read-only Goldfish reviewer agent adapter
    reviewer_canon = root / "agents" / "meigong-redteam-reviewer.md"
    reviewer_claude = root / ".claude-plugin" / "agents" / "meigong-redteam-reviewer.md"
    if not reviewer_canon.is_file():
        errors.append("Missing canonical reviewer: agents/meigong-redteam-reviewer.md")
    if not reviewer_claude.is_file():
        errors.append("Missing Claude reviewer adapter: .claude-plugin/agents/meigong-redteam-reviewer.md")
    else:
        rfm, rbody = parse_frontmatter(reviewer_claude.read_text(encoding="utf-8"))
        if set(rfm.get("tools", [])) != {"Read", "Grep", "Glob"}:
            errors.append(f"[claude-reviewer] tools must be exactly [Read, Grep, Glob], got {rfm.get('tools')}")
        if rfm.get("model") != "inherit":
            errors.append("[claude-reviewer] model must be 'inherit'")
        if rfm.get("omitClaudeMd") is not True:
            errors.append("[claude-reviewer] omitClaudeMd must be true")
        if "memory" in rfm:
            errors.append("[claude-reviewer] memory key is forbidden for fresh-context isolation")
        if "${CLAUDE_PLUGIN_ROOT}/agents/meigong-redteam-reviewer.md" not in rbody:
            errors.append("[claude-reviewer] must reference ${CLAUDE_PLUGIN_ROOT}/agents/meigong-redteam-reviewer.md")

    # 4. Validate JSON assets
    for rel_json in ("meigong/assets/visual_matrix.json", "evals/evals.json"):
        jpath = root / rel_json
        if not jpath.is_file():
            errors.append(f"Missing JSON asset: {rel_json}")
        else:
            try:
                json.loads(jpath.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                errors.append(f"Invalid JSON in {rel_json}: {exc}")

    # 5. Repo-wide Markdown link, #anchor, and GFM table checks (skip code blocks & inline backticks)
    anchor_cache: dict[Path, set[str]] = {}
    for md_path in _iter_repo_markdown(root):
        raw = md_path.read_text(encoding="utf-8", errors="replace")
        stripped = strip_code(raw)
        rel_md = md_path.relative_to(root).as_posix()

        for match in MD_LINK_RE.finditer(stripped):
            target = match.group(1).strip()
            if not target or target.startswith(("http://", "https://", "mailto:", "file://", "data:")):
                continue
            if target.startswith("#"):
                target_file = md_path.resolve()
                frag = target[1:]
            else:
                path_part, sep, frag = target.partition("#")
                if not path_part:
                    continue
                target_file = (md_path.parent / path_part).resolve()
                if not target_file.exists():
                    errors.append(f"[{rel_md}] Broken relative link: {target}")
                    continue
                if not sep:
                    continue
            if frag and target_file.suffix.lower() == ".md":
                if target_file not in anchor_cache:
                    anchor_cache[target_file] = extract_anchors(target_file)
                if frag.lower() not in anchor_cache[target_file]:
                    errors.append(f"[{rel_md}] Broken heading anchor: {target}")

        for tbl_err in check_gfm_tables(md_path, stripped):
            errors.append(f"[{rel_md}] {tbl_err}")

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
    parser = argparse.ArgumentParser(description="Validate Meigong Agent Skills repo (stdlib only).")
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
