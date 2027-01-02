"""Zero-dependency cross-platform installer for Meigong Skills V6.1.0.

Supports:
  - claude       (~/.claude/skills or ./.claude/skills)
  - codex        (~/.codex/skills or ./.codex/skills)
  - antigravity  (~/.gemini/config/skills or ./.agents/skills)
  - cursor       (~/.cursor/skills or ./.cursor/skills)
  - windsurf     (~/.codeium/windsurf/skills or ./.windsurf/skills)
  - gemini       (~/.gemini/skills or ./.gemini/skills)
  - openclaw     (~/.openclaw/skills or ./.openclaw/skills)
  - custom       (--dest <path>)

Features:
  - Install all 8 skills or a specific subset (--skills meigong-sku-card meigong-main-image)
  - Automatic core hydration: installing any static specialist automatically includes `meigong`
    (shared QA CLI, visual matrix, templates, and references). Pass --no-deps to skip;
    --standalone-bundle is accepted as an explicit alias for the default hydration behavior.
  - Excludes development files (__pycache__, *.pyc, .DS_Store, tests/, test_scenarios.yaml)
  - Post-install relative Markdown link integrity check across installed SKILL.md files

Usage:
  python3 scripts/install.py --target claude --scope user --skills all
  python3 scripts/install.py --target antigravity --scope project --skills meigong-sku-card
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

ALL_SKILLS = [
    "meigong",
    "meigong-product-retouch",
    "meigong-main-image",
    "meigong-detail-page",
    "meigong-sku-card",
    "meigong-photo-replacement",
    "meigong-technical-visual",
    "meigong-video",
]

STATIC_SPECIALISTS = {
    "meigong-product-retouch",
    "meigong-main-image",
    "meigong-detail-page",
    "meigong-sku-card",
    "meigong-photo-replacement",
    "meigong-technical-visual",
}

TARGETS = {
    "claude": {"user": "~/.claude/skills", "project": ".claude/skills"},
    "codex": {"user": "~/.codex/skills", "project": ".codex/skills"},
    "antigravity": {"user": "~/.gemini/config/skills", "project": ".agents/skills"},
    "cursor": {"user": "~/.cursor/skills", "project": ".cursor/skills"},
    "windsurf": {"user": "~/.codeium/windsurf/skills", "project": ".windsurf/skills"},
    "gemini": {"user": "~/.gemini/skills", "project": ".gemini/skills"},
    "openclaw": {"user": "~/.openclaw/skills", "project": ".openclaw/skills"},
}

_MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
_FENCE_RE = re.compile(r"```.*?```", re.DOTALL)


def resolve_dest(target: str, scope: str, custom_dest: Path | None, cwd: Path) -> Path:
    if custom_dest is not None:
        return custom_dest.expanduser().resolve()
    raw = TARGETS[target][scope]
    p = Path(raw).expanduser()
    return p.resolve() if p.is_absolute() else (cwd / p).resolve()


def _verify_installed_links(dest_dir: Path, installed: list[str]) -> list[str]:
    broken: list[str] = []
    for s in installed:
        skill_md = dest_dir / s / "SKILL.md"
        if not skill_md.is_file():
            continue
        text = _FENCE_RE.sub("", skill_md.read_text(encoding="utf-8"))
        for match in _MD_LINK_RE.finditer(text):
            target = match.group(1).strip()
            if not target or target.startswith(("http://", "https://", "#", "mailto:")):
                continue
            rel_path = target.split("#", 1)[0]
            if not rel_path:
                continue
            resolved = (skill_md.parent / rel_path).resolve()
            if not resolved.exists():
                broken.append(f"{s}/SKILL.md -> {target}")
    return broken


def install_skills(
    repo_root: Path,
    dest_dir: Path,
    skills: list[str],
    mode: str = "copy",
    force: bool = False,
    dry_run: bool = False,
    include_deps: bool = True,
) -> dict:
    repo_root = repo_root.resolve()
    dest_dir = dest_dir.resolve()
    selected = list(ALL_SKILLS) if (skills == ["all"] or "all" in skills) else list(dict.fromkeys(skills))
    for s in selected:
        if s not in ALL_SKILLS:
            raise ValueError(f"Unknown skill '{s}'. Available: {', '.join(ALL_SKILLS)}")
        if not (repo_root / s / "SKILL.md").is_file():
            raise FileNotFoundError(f"Skill source missing: {repo_root / s}")

    auto_added: list[str] = []
    if include_deps and any(s in STATIC_SPECIALISTS for s in selected) and "meigong" not in selected:
        selected.insert(0, "meigong")
        auto_added.append("meigong")

    actions = []
    if not dry_run:
        dest_dir.mkdir(parents=True, exist_ok=True)

    for s in selected:
        src = repo_root / s
        dst = dest_dir / s
        existed = dst.exists() or dst.is_symlink()
        if existed and not force:
            actions.append({"skill": s, "status": "skipped_exists", "dest": str(dst)})
            continue
        if not dry_run:
            if existed:
                if dst.is_symlink() or dst.is_file():
                    dst.unlink()
                else:
                    shutil.rmtree(dst)
            if mode == "symlink":
                os.symlink(src, dst, target_is_directory=True)
            else:
                shutil.copytree(
                    src,
                    dst,
                    ignore=shutil.ignore_patterns(
                        "__pycache__", "*.pyc", ".DS_Store", "tests", "test_scenarios.yaml"
                    ),
                )
        actions.append(
            {
                "skill": s,
                "status": f"would_{mode}" if dry_run else f"installed_{mode}",
                "source": str(src),
                "dest": str(dst),
            }
        )

    broken_links = [] if dry_run else _verify_installed_links(dest_dir, selected)
    return {
        "dest_dir": str(dest_dir),
        "mode": mode,
        "dry_run": dry_run,
        "auto_added": auto_added,
        "count": len(actions),
        "broken_links": broken_links,
        "actions": actions,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cross-platform installer for Meigong Skills V6.1.0")
    parser.add_argument(
        "--target",
        choices=(*TARGETS.keys(), "custom"),
        default="claude",
        help="Target AI coding agent platform (default: claude)",
    )
    parser.add_argument(
        "--scope",
        choices=("user", "project"),
        default="user",
        help="Install globally for user or locally in current project (default: user)",
    )
    parser.add_argument("--dest", type=Path, help="Explicit destination skills directory (overrides --target/--scope)")
    parser.add_argument(
        "--skills",
        nargs="+",
        default=["all"],
        help="Skills to install: 'all' or space-separated names",
    )
    parser.add_argument("--mode", choices=("copy", "symlink"), default="copy")
    parser.add_argument("--force", action="store_true", help="Overwrite existing installed skill directories")
    parser.add_argument("--dry-run", action="store_true", help="Preview installation without writing files")
    parser.add_argument(
        "--standalone-bundle",
        action="store_true",
        help="Explicitly enable automatic co-installation of `meigong` core scripts/templates (enabled by default for static specialists).",
    )
    parser.add_argument(
        "--no-deps",
        action="store_true",
        help="Do not auto-install `meigong` core when selecting a single static specialist (CLI checks require `meigong`).",
    )
    parser.add_argument("--json", action="store_true", help="Output JSON result")
    args = parser.parse_args(argv)

    if args.target == "custom" and args.dest is None:
        parser.error("--target custom requires --dest <path>")

    include_deps = not args.no_deps or args.standalone_bundle
    repo_root = Path(__file__).resolve().parents[1]
    dest = resolve_dest(args.target, args.scope, args.dest, Path.cwd())
    try:
        res = install_skills(
            repo_root,
            dest,
            args.skills,
            mode=args.mode,
            force=args.force,
            dry_run=args.dry_run,
            include_deps=include_deps,
        )
    except (OSError, ValueError) as exc:
        print(json.dumps({"pass": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"Destination: {res['dest_dir']} (mode={res['mode']}, dry_run={res['dry_run']})")
        if res["auto_added"]:
            print(f"  Auto-included core dependency: {', '.join(res['auto_added'])}")
        for act in res["actions"]:
            print(f"  - {act['skill']}: {act['status']} -> {act['dest']}")
        if res["broken_links"]:
            print(f"  WARN broken relative links: {res['broken_links']}", file=sys.stderr)
    return 0 if not res["broken_links"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
