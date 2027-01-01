"""Zero-dependency cross-platform installer for Meigong Skills V6.0.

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
  - Copy or symlink mode (--mode copy|symlink)
  - Automatic standalone hydration: when installing a single static specialist without `meigong`,
    optionally copies shared QA scripts/templates into the target if --standalone-bundle is passed.

Usage:
  python3 scripts/install.py --target claude --scope user --skills all
  python3 scripts/install.py --target antigravity --scope project --dest /path/to/repo/.agents/skills
"""
from __future__ import annotations

import argparse
import json
import os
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

TARGETS = {
    "claude": {"user": "~/.claude/skills", "project": ".claude/skills"},
    "codex": {"user": "~/.codex/skills", "project": ".codex/skills"},
    "antigravity": {"user": "~/.gemini/config/skills", "project": ".agents/skills"},
    "cursor": {"user": "~/.cursor/skills", "project": ".cursor/skills"},
    "windsurf": {"user": "~/.codeium/windsurf/skills", "project": ".windsurf/skills"},
    "gemini": {"user": "~/.gemini/skills", "project": ".gemini/skills"},
    "openclaw": {"user": "~/.openclaw/skills", "project": ".openclaw/skills"},
}


def resolve_dest(target: str, scope: str, custom_dest: Path | None, cwd: Path) -> Path:
    if custom_dest is not None:
        return custom_dest.expanduser().resolve()
    raw = TARGETS[target][scope]
    p = Path(raw).expanduser()
    return p.resolve() if p.is_absolute() else (cwd / p).resolve()


STATIC_SPECIALISTS = {
    "meigong-product-retouch",
    "meigong-main-image",
    "meigong-detail-page",
    "meigong-sku-card",
    "meigong-photo-replacement",
    "meigong-technical-visual",
}

SHARED_QA_SCRIPTS = (
    "check_image.py",
    "contact_sheet.py",
    "export_pack.py",
    "macro_compare.py",
    "prompt_lint.py",
    "qa_dashboard.py",
    "quick_board.py",
    "release_check.py",
    "set_dedup.py",
)


def install_skills(
    repo_root: Path,
    dest_dir: Path,
    skills: list[str],
    mode: str = "copy",
    force: bool = False,
    dry_run: bool = False,
    standalone_bundle: bool = False,
) -> dict:
    repo_root = repo_root.resolve()
    dest_dir = dest_dir.resolve()
    selected = ALL_SKILLS if skills == ["all"] or "all" in skills else skills
    for s in selected:
        if s not in ALL_SKILLS:
            raise ValueError(f"Unknown skill '{s}'. Available: {', '.join(ALL_SKILLS)}")
        if not (repo_root / s / "SKILL.md").is_file():
            raise FileNotFoundError(f"Skill source missing: {repo_root / s}")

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
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
                )
        bundled: list[str] = []
        should_bundle = (
            standalone_bundle
            and "meigong" not in selected
            and s in STATIC_SPECIALISTS
            and mode == "copy"
        )
        if should_bundle:
            shared_src_dir = repo_root / "meigong" / "scripts"
            target_scripts_dir = dst / "scripts"
            for script_name in SHARED_QA_SCRIPTS:
                sp = shared_src_dir / script_name
                if not sp.is_file():
                    continue
                if not dry_run:
                    target_scripts_dir.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(sp, target_scripts_dir / script_name)
                bundled.append(script_name)

        act_entry: dict = {
            "skill": s,
            "status": f"would_{mode}" if dry_run else f"installed_{mode}",
            "source": str(src),
            "dest": str(dst),
        }
        if bundled:
            act_entry["bundled_scripts"] = bundled
        actions.append(act_entry)

    return {
        "dest_dir": str(dest_dir),
        "mode": mode,
        "dry_run": dry_run,
        "standalone_bundle": standalone_bundle,
        "count": len(actions),
        "actions": actions,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cross-platform installer for Meigong Skills V6.0")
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
        help="When installing static specialist(s) without 'meigong' in copy mode, bundle shared QA scripts into each target's scripts/",
    )
    parser.add_argument("--json", action="store_true", help="Output JSON result")
    args = parser.parse_args(argv)

    if args.target == "custom" and args.dest is None:
        parser.error("--target custom requires --dest <path>")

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
            standalone_bundle=args.standalone_bundle,
        )
    except (OSError, ValueError) as exc:
        print(json.dumps({"pass": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"Destination: {res['dest_dir']} (mode={res['mode']}, dry_run={res['dry_run']})")
        for act in res["actions"]:
            print(f"  - {act['skill']}: {act['status']} -> {act['dest']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
