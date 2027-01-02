"""BRAND_DESIGN.md 双层视觉宪章工具（100% Python stdlib，零第三方依赖）。

借鉴 google-labs-code/design.md 双层规范（YAML 规范 Token + Markdown 设计意图）与
stitch-skills 自然语言色名+功能角色约束，为 meigong 提供持久化品牌视觉单源真相：

子命令：
  init <output.md> [--brand NAME] [--platform ID] [--force]
      从内置模板生成项目级 BRAND_DESIGN.md
  lint <BRAND_DESIGN.md> [--json]
      校验 YAML 语法、必需字段、HEX 色值、{token.path} 引用、WCAG 2.1 对比度、
      正文与 Token 色值漂移、重复章节标题与认知负荷上限
  diff <old.md> <new.md> [--json]
      对比两版 BRAND_DESIGN.md 的 Token 变更与 lint 回归状态
  prompt-block <BRAND_DESIGN.md> [--json]
      提取可直接注入 5S+R 提示词的 DESIGN SYSTEM (REQUIRED) 约束块
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
TEMPLATE_PATH = SKILL_ROOT / "assets" / "templates" / "BRAND_DESIGN.md"

HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
HEX_IN_TEXT_RE = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
TOKEN_REF_RE = re.compile(r"^\{([a-zA-Z0-9_.-]+)\}$")
HEADING_RE = re.compile(r"^##\s+(.+?)\s*#*\s*$")
FENCE_RE = re.compile(r"```.*?```|~~~.*?~~~", re.DOTALL)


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


def _parse_scalar(raw: str) -> Any:
    s = raw.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
        return s[1:-1]
    low = s.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if low in ("null", "~"):
        return None
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if re.fullmatch(r"-?\d+\.\d+", s):
        return float(s)
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(item) for item in inner.split(",")]
    return s


def parse_yaml_subset(yaml_text: str) -> dict[str, Any]:
    """Stdlib-only YAML subset parser supporting nested maps, lists, numbers, booleans, and duplicate-key rejection."""
    lines = yaml_text.splitlines()
    root: dict[str, Any] = {}
    stack: list[tuple[int, dict[str, Any]]] = [(-1, root)]

    for lineno, raw in enumerate(lines, start=1):
        cleaned = _strip_inline_comment(raw).rstrip()
        if not cleaned.strip():
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        stripped = cleaned.lstrip(" ")
        if ":" not in stripped:
            raise ValueError(f"YAML line {lineno} missing ':': {raw!r}")
        key_part, val_part = stripped.split(":", 1)
        key = key_part.strip()
        val_raw = val_part.strip()

        while len(stack) > 1 and indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]
        if key in parent:
            raise ValueError(f"Duplicate YAML key '{key}' at line {lineno}")

        if val_raw == "":
            nested: dict[str, Any] = {}
            parent[key] = nested
            stack.append((indent, nested))
        else:
            parent[key] = _parse_scalar(val_raw)
    return root


def parse_brand_design_text(text: str) -> tuple[dict[str, Any], str]:
    """Split a BRAND_DESIGN.md document into (tokens_dict, markdown_body)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("Missing opening YAML frontmatter delimiter '---'")
    end_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        raise ValueError("Missing closing YAML frontmatter delimiter '---'")
    yaml_chunk = "\n".join(lines[1:end_idx])
    tokens = parse_yaml_subset(yaml_chunk)
    body = "\n".join(lines[end_idx + 1 :])
    return tokens, body


def flatten_tokens(obj: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    """Flatten nested dicts into dot-separated token paths."""
    out: dict[str, Any] = {}
    for k, v in obj.items():
        path = f"{prefix}.{k}" if prefix else str(k)
        if isinstance(v, dict):
            out.update(flatten_tokens(v, path))
        else:
            out[path] = v
    return out


def normalize_hex(color: str) -> str | None:
    s = str(color).strip()
    if not HEX_COLOR_RE.match(s):
        return None
    if len(s) == 4:
        return "#" + "".join(ch * 2 for ch in s[1:]).upper()
    return s.upper()


def _srgb_channel(val_255: int) -> float:
    c = val_255 / 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(hex_color: str) -> float:
    norm = normalize_hex(hex_color)
    if norm is None:
        raise ValueError(f"Invalid hex color: {hex_color!r}")
    r = int(norm[1:3], 16)
    g = int(norm[3:5], 16)
    b = int(norm[5:7], 16)
    return 0.2126 * _srgb_channel(r) + 0.7152 * _srgb_channel(g) + 0.0722 * _srgb_channel(b)


def contrast_ratio(hex_a: str, hex_b: str) -> float:
    """Compute WCAG 2.1 contrast ratio in [1.0, 21.0]."""
    la = relative_luminance(hex_a)
    lb = relative_luminance(hex_b)
    hi, lo = (la, lb) if la >= lb else (lb, la)
    return (hi + 0.05) / (lo + 0.05)


def _resolve_token_value(val: Any, flat_tokens: dict[str, Any]) -> tuple[Any, str | None]:
    if isinstance(val, str):
        m = TOKEN_REF_RE.match(val.strip())
        if m:
            ref = m.group(1)
            if ref in flat_tokens:
                return flat_tokens[ref], ref
            return None, ref
    return val, None


def _extract_sections(body: str) -> list[tuple[str, str]]:
    """Extract top-level ## sections while ignoring fenced code blocks."""
    cleaned = FENCE_RE.sub("", body)
    sections: list[tuple[str, list[str]]] = []
    for line in cleaned.splitlines():
        m = HEADING_RE.match(line)
        if m:
            sections.append((m.group(1).strip(), []))
        elif sections:
            sections[-1][1].append(line)
    return [(title, "\n".join(content).strip()) for title, content in sections]


def lint_brand_design(path: Path) -> dict[str, Any]:
    """Validate BRAND_DESIGN.md tokens, references, WCAG contrast, prose sync, and structure."""
    findings: list[dict[str, Any]] = []

    def add(severity: str, rule: str, loc: str, message: str) -> None:
        findings.append(
            {
                "severity": severity,
                "rule": rule,
                "path": loc,
                "message": message,
            }
        )

    if not path.is_file():
        add("error", "file-missing", str(path), f"文件不存在：{path}")
        return _finalize_lint(path, findings, {})

    text = path.read_text(encoding="utf-8")
    try:
        tokens, body = parse_brand_design_text(text)
    except ValueError as exc:
        add("error", "frontmatter-parse", "frontmatter", str(exc))
        return _finalize_lint(path, findings, {})

    # 1. Required top-level sections in YAML tokens
    for req_key in ("name", "colors", "typography", "components"):
        if req_key not in tokens or not tokens[req_key]:
            add("error", "required-token-group", req_key, f"缺少必需顶层字段 '{req_key}'")

    flat = flatten_tokens(tokens)

    # 2. Validate color tokens
    colors_raw = tokens.get("colors")
    color_hex_map: dict[str, str] = {}
    if isinstance(colors_raw, dict):
        flat_colors = flatten_tokens(colors_raw, "colors")
        for cpath, cval in flat_colors.items():
            norm = normalize_hex(str(cval))
            if norm is None:
                add("error", "invalid-hex-color", cpath, f"色值 '{cval}' 不是合法的 #RGB/#RRGGBB 格式")
            else:
                color_hex_map[cpath] = norm
        accent_keys = [k for k in flat_colors if "accent" in k.casefold() and "on_accent" not in k.casefold()]
        if len(accent_keys) > 2:
            add(
                "warning",
                "too-many-accents",
                "colors",
                f"定义了 {len(accent_keys)} 个 accent 强调色（{', '.join(accent_keys)}），工业/电商单图建议收束为 1 个主强调色",
            )
    elif colors_raw is not None:
        add("error", "invalid-colors-type", "colors", "'colors' 必须是键值映射")

    # 3. Validate typography tokens
    typo_raw = tokens.get("typography")
    if isinstance(typo_raw, dict):
        for tname, tval in typo_raw.items():
            if not isinstance(tval, dict) or not tval.get("fontFamily"):
                add("warning", "typography-missing-family", f"typography.{tname}", "建议声明 fontFamily")
    elif typo_raw is not None:
        add("error", "invalid-typography-type", "typography", "'typography' 必须是映射")

    # 4. Validate layout cognitive budget
    layout_raw = tokens.get("layout")
    if isinstance(layout_raw, dict):
        chunks = layout_raw.get("max_info_chunks")
        if isinstance(chunks, (int, float)) and chunks > 4:
            add(
                "warning",
                "cognitive-load-chunks",
                "layout.max_info_chunks",
                f"max_info_chunks={chunks} 超过 4 项工作记忆上限（Cowan 法则），易造成缩图信息过载",
            )
        quiet_ratio = layout_raw.get("quiet_area_min_ratio")
        if isinstance(quiet_ratio, (int, float)) and not (0.0 < quiet_ratio <= 0.8):
            add(
                "warning",
                "quiet-area-ratio",
                "layout.quiet_area_min_ratio",
                f"quiet_area_min_ratio={quiet_ratio} 超出合理区间 (0, 0.8]",
            )

    # 5. Validate components token references & WCAG 2.1 contrast ratios
    comps_raw = tokens.get("components")
    if isinstance(comps_raw, dict):
        for comp_name, comp_cfg in comps_raw.items():
            if not isinstance(comp_cfg, dict):
                add("error", "invalid-component", f"components.{comp_name}", "组件定义必须是键值映射")
                continue
            resolved: dict[str, Any] = {}
            for prop, raw_val in comp_cfg.items():
                val, ref_name = _resolve_token_value(raw_val, flat)
                if ref_name is not None and val is None:
                    add(
                        "error",
                        "broken-token-ref",
                        f"components.{comp_name}.{prop}",
                        f"未找到引用的 token: '{{{ref_name}}}'",
                    )
                else:
                    resolved[prop] = val

            fg_raw = resolved.get("textColor")
            bg_raw = resolved.get("backgroundColor")
            if fg_raw is not None and bg_raw is not None:
                fg_hex = normalize_hex(str(fg_raw))
                bg_hex = normalize_hex(str(bg_raw))
                if fg_hex is None:
                    add("error", "invalid-hex-color", f"components.{comp_name}.textColor", f"无效色值：{fg_raw!r}")
                if bg_hex is None:
                    add(
                        "error",
                        "invalid-hex-color",
                        f"components.{comp_name}.backgroundColor",
                        f"无效色值：{bg_raw!r}",
                    )
                if fg_hex and bg_hex:
                    ratio = contrast_ratio(fg_hex, bg_hex)
                    if ratio < 3.0:
                        add(
                            "error",
                            "wcag-contrast-fail",
                            f"components.{comp_name}",
                            f"textColor ({fg_hex}) / backgroundColor ({bg_hex}) 对比度仅 {ratio:.2f}:1（低于 3.0:1 最低可读门槛）",
                        )
                    elif ratio < 4.5:
                        add(
                            "warning",
                            "wcag-contrast-aa-large-only",
                            f"components.{comp_name}",
                            f"textColor ({fg_hex}) / backgroundColor ({bg_hex}) 对比度 {ratio:.2f}:1（仅满足大字 AA ≥3.0，正文需 ≥4.5:1）",
                        )
                    else:
                        level = "AAA" if ratio >= 7.0 else "AA"
                        add(
                            "info",
                            "wcag-contrast-pass",
                            f"components.{comp_name}",
                            f"textColor ({fg_hex}) / backgroundColor ({bg_hex}) 对比度 {ratio:.2f}:1 — 通过 WCAG {level}",
                        )

    # 6. Validate Markdown sections (duplicate headings & prose hex drift)
    sections = _extract_sections(body)
    seen_headings: set[str] = set()
    for title, _content in sections:
        key = title.casefold()
        if key in seen_headings:
            add("error", "duplicate-section", f"## {title}", f"重复的二级章节标题：'## {title}'")
        seen_headings.add(key)

    if len(sections) < 3:
        add(
            "warning",
            "sparse-rationale",
            "markdown",
            f"Markdown 正文仅有 {len(sections)} 个二级章节，建议补全视觉气质、色板角色、字体与 Do's/Don'ts 说明",
        )

    # Check prose hex codes in Color section match declared tokens (ignore #FFFFFF white-bg master exception note)
    declared_hexes = set(color_hex_map.values()) | {"#FFFFFF"}
    for title, content in sections:
        if any(kw in title.casefold() for kw in ("色板", "color", "palette")):
            prose_hexes = {normalize_hex(h) for h in HEX_IN_TEXT_RE.findall(content)}
            prose_hexes.discard(None)
            undeclared = sorted(h for h in prose_hexes if h and h not in declared_hexes)
            if undeclared:
                add(
                    "warning",
                    "prose-token-color-drift",
                    f"## {title}",
                    f"正文中出现未在 YAML colors 中声明的色值：{', '.join(undeclared)}（存在文档与 Token 漂移）",
                )

    return _finalize_lint(path, findings, tokens)


def _finalize_lint(path: Path, findings: list[dict[str, Any]], tokens: dict[str, Any]) -> dict[str, Any]:
    errors = sum(1 for f in findings if f["severity"] == "error")
    warnings = sum(1 for f in findings if f["severity"] == "warning")
    infos = sum(1 for f in findings if f["severity"] == "info")
    return {
        "file": str(path),
        "brand": tokens.get("name", ""),
        "pass": errors == 0,
        "summary": {"errors": errors, "warnings": warnings, "infos": infos},
        "findings": findings,
    }


def diff_brand_design(old_path: Path, new_path: Path) -> dict[str, Any]:
    """Compare two BRAND_DESIGN.md versions for token changes and lint regressions."""
    old_lint = lint_brand_design(old_path)
    new_lint = lint_brand_design(new_path)

    old_tokens, _ = parse_brand_design_text(old_path.read_text(encoding="utf-8"))
    new_tokens, _ = parse_brand_design_text(new_path.read_text(encoding="utf-8"))

    groups = ("colors", "typography", "layout", "components")
    token_diff: dict[str, dict[str, list[str]]] = {}
    for grp in groups:
        old_flat = flatten_tokens(old_tokens.get(grp, {})) if isinstance(old_tokens.get(grp), dict) else {}
        new_flat = flatten_tokens(new_tokens.get(grp, {})) if isinstance(new_tokens.get(grp), dict) else {}
        old_keys = set(old_flat.keys())
        new_keys = set(new_flat.keys())
        token_diff[grp] = {
            "added": sorted(new_keys - old_keys),
            "removed": sorted(old_keys - new_keys),
            "modified": sorted(k for k in (old_keys & new_keys) if old_flat[k] != new_flat[k]),
        }

    delta_errors = new_lint["summary"]["errors"] - old_lint["summary"]["errors"]
    delta_warnings = new_lint["summary"]["warnings"] - old_lint["summary"]["warnings"]
    regression = delta_errors > 0 or (new_lint["summary"]["errors"] > 0 and not new_lint["pass"])

    return {
        "before_file": str(old_path),
        "after_file": str(new_path),
        "tokens": token_diff,
        "findings": {
            "before": old_lint["summary"],
            "after": new_lint["summary"],
            "delta": {"errors": delta_errors, "warnings": delta_warnings},
        },
        "regression": regression,
    }


def extract_prompt_block(path: Path) -> dict[str, Any]:
    """Generate a compact DESIGN SYSTEM (REQUIRED) block suitable for 5S+R prompts."""
    tokens, body = parse_brand_design_text(path.read_text(encoding="utf-8"))
    sections = _extract_sections(body)

    # Extract color descriptions from prose if available
    prose_color_lines: list[str] = []
    donts_lines: list[str] = []
    for title, content in sections:
        low = title.casefold()
        if any(kw in low for kw in ("色板", "color", "palette")):
            for line in content.splitlines():
                s = line.strip()
                if s.startswith(("-", "*")) and HEX_IN_TEXT_RE.search(s):
                    clean = re.sub(r"^[-*]\s+", "", s).replace("**", "").replace("`", "").strip()
                    prose_color_lines.append(clean)
        if any(kw in low for kw in ("don't", "红线", "禁止")):
            for line in content.splitlines():
                s = line.strip()
                if s.startswith(("-", "*")) and ("Don't" in s or "严禁" in s or "禁止" in s):
                    clean = re.sub(r"^[-*]\s+", "", s).replace("**", "").replace("`", "").strip()
                    donts_lines.append(clean)

    brand = tokens.get("name", "Unnamed Brand")
    platform = tokens.get("platform_primary", "general")
    surface_mode = tokens.get("surface_mode", "industrial_catalog")
    layout = tokens.get("layout", {}) if isinstance(tokens.get("layout"), dict) else {}
    max_chunks = layout.get("max_info_chunks", 4)
    quiet_ratio = layout.get("quiet_area_min_ratio", 0.25)

    lines = [
        "**DESIGN SYSTEM (REQUIRED — from BRAND_DESIGN.md):**",
        f"- Brand: {brand} | Platform: {platform} | Mode: {surface_mode}",
    ]
    if prose_color_lines:
        lines.append("- Color Roles:")
        for cl in prose_color_lines[:7]:
            lines.append(f"  - {cl}")
    elif isinstance(tokens.get("colors"), dict):
        lines.append("- Colors: " + ", ".join(f"{k}={v}" for k, v in flatten_tokens(tokens["colors"]).items()))

    if isinstance(tokens.get("typography"), dict):
        typo_parts = []
        for k, v in tokens["typography"].items():
            if isinstance(v, dict) and v.get("fontFamily"):
                typo_parts.append(f"{k}: {v['fontFamily']} ({v.get('weight', 'regular')})")
        if typo_parts:
            lines.append("- Typography: " + " | ".join(typo_parts))

    lines.append(
        f"- Cognitive & Quiet Area Budget: <= {max_chunks} info chunks per frame; quiet area >= {int(round(float(quiet_ratio) * 100))}%; preserve exact SI unit casing (mPa != MPa)."
    )
    if donts_lines:
        lines.append("- Brand Redlines:")
        for dl in donts_lines[:4]:
            lines.append(f"  - {dl}")

    block = "\n".join(lines)
    return {"file": str(path), "brand": brand, "prompt_block": block}


def init_brand_design(output_path: Path, brand: str = "", platform: str = "", force: bool = False) -> dict[str, Any]:
    """Scaffold a new BRAND_DESIGN.md from the canonical template."""
    if output_path.exists() and not force:
        raise FileExistsError(f"目标文件已存在：{output_path}（如确认覆盖请加 --force）")
    text = TEMPLATE_PATH.read_text(encoding="utf-8")
    if brand.strip():
        safe_brand = brand.strip().replace('"', '\\"')
        text = text.replace('name: "Industrial Precision Brand"', f'name: "{safe_brand}"', 1)
        text = text.replace("Industrial Precision Brand（按实际品牌替换）", brand.strip(), 1)
    if platform.strip():
        safe_plat = platform.strip().replace('"', '\\"')
        text = text.replace('platform_primary: "taobao_tmall"', f'platform_primary: "{safe_plat}"', 1)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(text, encoding="utf-8")
    return {"created": str(output_path), "brand": brand.strip() or "Industrial Precision Brand"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="meigong design",
        description="BRAND_DESIGN.md 双层视觉宪章管理（init / lint / diff / prompt-block）",
    )
    sub = parser.add_subparsers(dest="action", required=True)

    p_init = sub.add_parser("init", help="从模板初始化 BRAND_DESIGN.md")
    p_init.add_argument("output", type=Path, help="输出路径（如 work/BRAND_DESIGN.md）")
    p_init.add_argument("--brand", default="", help="品牌或系列名称")
    p_init.add_argument("--platform", default="", help="主平台 ID（如 taobao_tmall / amazon / jd_1688）")
    p_init.add_argument("--force", action="store_true", help="覆盖已有文件")

    p_lint = sub.add_parser("lint", help="校验 BRAND_DESIGN.md 语法、引用与 WCAG 对比度")
    p_lint.add_argument("file", type=Path, help="BRAND_DESIGN.md 路径")
    p_lint.add_argument("--json", action="store_true", help="输出 JSON")

    p_diff = sub.add_parser("diff", help="对比两版 BRAND_DESIGN.md 的 Token 变更与回归")
    p_diff.add_argument("old_file", type=Path, help="旧版 BRAND_DESIGN.md")
    p_diff.add_argument("new_file", type=Path, help="新版 BRAND_DESIGN.md")
    p_diff.add_argument("--json", action="store_true", help="输出 JSON")

    p_pb = sub.add_parser("prompt-block", help="提取可注入提示词的 DESIGN SYSTEM (REQUIRED) 约束块")
    p_pb.add_argument("file", type=Path, help="BRAND_DESIGN.md 路径")
    p_pb.add_argument("--json", action="store_true", help="输出 JSON")

    args = parser.parse_args(argv)

    if args.action == "init":
        try:
            res = init_brand_design(args.output, brand=args.brand, platform=args.platform, force=args.force)
        except FileExistsError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.action == "lint":
        res = lint_brand_design(args.file)
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            s = res["summary"]
            status = "PASS" if res["pass"] else "FAIL"
            print(
                f"[{status}] BRAND_DESIGN lint: {args.file} "
                f"(errors={s['errors']}, warnings={s['warnings']}, infos={s['infos']})"
            )
            for f in res["findings"]:
                print(f"  [{f['severity'].upper()}] ({f['rule']}) {f['path']}: {f['message']}")
        return 0 if res["pass"] else 1

    if args.action == "diff":
        try:
            res = diff_brand_design(args.old_file, args.new_file)
        except (OSError, ValueError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            status = "REGRESSION" if res["regression"] else "OK"
            print(f"[{status}] BRAND_DESIGN diff: {args.old_file} -> {args.new_file}")
            for grp, chg in res["tokens"].items():
                if any(chg.values()):
                    print(f"  {grp}: +{chg['added']} -{chg['removed']} ~{chg['modified']}")
            d = res["findings"]["delta"]
            print(f"  lint delta: errors={d['errors']:+d}, warnings={d['warnings']:+d}")
        return 1 if res["regression"] else 0

    if args.action == "prompt-block":
        try:
            res = extract_prompt_block(args.file)
        except (OSError, ValueError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(res["prompt_block"])
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
