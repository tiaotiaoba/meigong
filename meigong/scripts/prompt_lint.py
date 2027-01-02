"""发图前提示词预检与净化器（Prompt Linter & Sanitizer）。

拦截五大高发事故：
1. 未替换的模板占位符（〈...〉 / {{...}} / <Placeholder>；不误伤 <120度、>15度 等比较运算符）
2. 导致 AI 生成假 UI 边框/角标/水印的平台名与界面词（淘宝/Amazon/TikTok/小红书/watermark 等；不误伤 EXV-1688 型号）
3. 中国广告法极限词与夸大交付词（全网第一/最好/永久/100%还原/零差异 等；不误伤 绝对压力/绝对值/绝对零重叠/永久磁）
4. 容易引发反效果的否定词陷阱（不要阴影/去黑影/no watermark/不要脏背景/不要黑成一团 等）
5. 局部编辑缺 Keep Clause、无字/无叠加字/纯白无字母图缺原生包装刻字保护指令

用法：
  python prompt_lint.py --text "..." [--mode edit|generate|white-bg] [--protected "品牌名" "型号"] [--fix]
  python prompt_lint.py --file prompt.txt --mode edit
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PLATFORM_AND_UI_LEAKS = [
    # Platform names that cause hallucinated app chrome or badges
    "淘宝", "天猫", "拼多多", "京东", "小红书", "抖音", "快手", "1688",
    "amazon", "tiktok", "instagram", "facebook", "shopify", "pinterest",
    "rednote", "xiaohongshu", "youtube", "linkedin",
    # UI / ad chrome terms
    "截图", "详情页界面", "电商界面", "促销角标", "大促标签", "包邮角标", "假水印",
    "watermark", "screenshot", "ad badge", "sponsored", "promoted", "like button",
    "follow button", "buy now button", "comment section", "ui overlay",
]

AD_LAW_AND_EXAGGERATION_WORDS = [
    "全网第一", "销量第一", "行业第一", "国家级", "世界级", "最高级", "最佳", "最好",
    "顶级", "极品", "史上最强", "全网最低", "永久", "根治", "百分百",
    "绝对第一", "绝对领先", "绝对优势", "绝对安全", "绝对有效", "绝对保证", "绝对正品", "绝对低价",
    "100%还原", "完全一致", "零差异", "一模一样", "真机还原",
    "100% identical", "zero difference", "best in the world", "#1 selling",
]

_AD_EXEMPTIONS: dict[str, tuple[str, ...]] = {
    "永久": ("永久磁", "永久性磁", "永久磁铁"),
}

NEGATIVE_PHRASING_HINTS = {
    "去黑影": "改用正向布光描述：顶部大面积柔光箱与两侧柔光补光，底部仅留浅淡中性自然接触影",
    "无阴影": "改用正向描述：均匀柔和无影棚照明与极淡自然接地影",
    "不要阴影": "改用正向描述：均匀柔和无影棚照明与极淡自然接地影",
    "不要油污": "改用正向材质描述：干爽细喷砂哑光表面、洁净金属微哑光拉丝",
    "不要反光": "改用正向材质描述：大面积柔光漫反射呈现干爽哑光质感",
    "不要模糊": "改用正向清晰度描述：锐利微距对焦、清晰金属车削纹理与边缘轮廓",
    "不要水印": "改用正向描述：纯净无缝背景，仅保留产品本体原有铭牌与刻字",
    "不要脏背景": "改用正向背景描述：无缝均一纯净背景表面，细腻均匀光线过渡",
    "不要黑成一团": "改用正向轮廓光描述：主体后方补一道干净柔和的冷灰轮廓背光，清晰分离黑色壳体与线束边界",
    "no shadow": "prefer positive lighting: soft overhead diffused studio light with subtle neutral contact shadow",
    "no reflection": "prefer positive material: dry fine bead-blasted matte finish under soft diffused light",
    "no watermark": "prefer positive description: clean uninterrupted background keeping only native product markings",
}

NATIVE_TEXT_PRESERVE_SNIPPET = (
    "Preserve all original printed text, embossed markings, laser engravings, and nameplate details "
    "natively on the product body verbatim."
)

KEEP_CLAUSE_KEYWORDS = (
    "keep", "preserve", "unchanged", "锁定", "保持不变", "其余", "原样保留", "不动",
)

NO_TEXT_TRIGGERS = (
    "无文字", "无叠加文字", "无叠加字", "纯白无字", "无字母图", "零叠加文字",
    "no text", "no overlay text", "text-free", "without text",
)

PLACEHOLDER_PATTERNS = [
    re.compile(r"〈[^〉]{1,80}〉"),
    re.compile(r"\{\{[^}]{1,80}\}\}"),
    # Require leading letter/CJK/underscore and disallow spaces so comparisons like "<120度 且倾角 >15度" pass
    re.compile(r"<(?![0-9+\-=\s])[A-Za-z_\u4e00-\u9fff][A-Za-z0-9_\-\u4e00-\u9fff]{0,30}>"),
]

_MODEL_1688_RE = re.compile(
    r"(?<![A-Za-z0-9_\-/])1688(?![A-Za-z0-9_\-/]|mm|cm|m\b|V\b|W\b|A\b|Hz|Pa)",
    re.IGNORECASE,
)


def _mask_protected(text: str, protected: list[str]) -> tuple[str, dict[str, str]]:
    mapping: dict[str, str] = {}
    masked = text
    for i, phrase in enumerate(sorted(set(p for p in protected if p.strip()), key=len, reverse=True)):
        # Use NUL sentinel so protected tokens never trigger placeholder regexes
        token = f"\x00PROT_{i}\x00"
        if phrase in masked:
            masked = masked.replace(phrase, token)
            mapping[token] = phrase
    return masked, mapping


def _restore_protected(text: str, mapping: dict[str, str]) -> str:
    restored = text
    for token, phrase in mapping.items():
        restored = restored.replace(token, phrase)
    return restored


def _contains_term(text: str, term: str) -> bool:
    if term == "1688":
        return _MODEL_1688_RE.search(text) is not None
    if term == "watermark":
        cleaned = re.sub(r"\bno\s+watermark\b", "", text, flags=re.IGNORECASE)
        return re.search(r"(?<![A-Za-z0-9])watermark(?![A-Za-z0-9])", cleaned, re.IGNORECASE) is not None
    if re.search(r"[\u4e00-\u9fff]", term):
        exemptions = _AD_EXEMPTIONS.get(term, ())
        cleaned = text
        for ex in exemptions:
            cleaned = cleaned.replace(ex, "")
        return term in cleaned
    return re.search(rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])", text, re.IGNORECASE) is not None


def _remove_term(text: str, term: str) -> str:
    if term == "1688":
        return _MODEL_1688_RE.sub("", text)
    if term == "watermark":
        # Preserve "no watermark" phrase while removing standalone watermark mentions
        sentinel = "\x00NO_WM\x00"
        temp = re.sub(r"\bno\s+watermark\b", sentinel, text, flags=re.IGNORECASE)
        temp = re.sub(r"(?<![A-Za-z0-9])watermark(?![A-Za-z0-9])", "", temp, flags=re.IGNORECASE)
        return temp.replace(sentinel, "no watermark")
    if re.search(r"[\u4e00-\u9fff]", term):
        return text.replace(term, "")
    return re.sub(rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])", "", text, flags=re.IGNORECASE)


def lint_prompt(
    prompt: str,
    mode: str = "generate",
    protected: list[str] | None = None,
    auto_fix: bool = False,
) -> dict:
    protected_list = protected or []
    masked, mapping = _mask_protected(prompt, protected_list)

    errors: list[dict] = []
    warnings: list[dict] = []

    # 1. Unreplaced template placeholders (HARD ERROR)
    found_placeholders: list[str] = []
    for pat in PLACEHOLDER_PATTERNS:
        found_placeholders.extend(pat.findall(masked))
    if found_placeholders:
        errors.append(
            {
                "rule": "unreplaced_placeholder",
                "message": f"存在未替换的模板占位符：{', '.join(dict.fromkeys(found_placeholders))}",
            }
        )

    # 2. Platform & UI leak words (HARD ERROR)
    leaks = [w for w in PLATFORM_AND_UI_LEAKS if _contains_term(masked, w)]
    if leaks:
        errors.append(
            {
                "rule": "platform_ui_leak",
                "words": leaks,
                "message": f"提示词包含易触发假 UI/角标/水印的平台或界面词：{', '.join(leaks)}",
            }
        )

    # 3. Advertising law & exaggerated claims (HARD ERROR)
    ad_hits = [w for w in AD_LAW_AND_EXAGGERATION_WORDS if _contains_term(masked, w)]
    if ad_hits:
        errors.append(
            {
                "rule": "ad_law_or_exaggeration",
                "words": ad_hits,
                "message": f"包含广告法违禁绝对化用语或禁用的夸大表述：{', '.join(ad_hits)}",
            }
        )

    # 4. Negative phrasing traps (WARNING)
    neg_hits = []
    for neg, hint in NEGATIVE_PHRASING_HINTS.items():
        if _contains_term(masked, neg):
            neg_hits.append({"term": neg, "suggestion": hint})
    if neg_hits:
        warnings.append(
            {
                "rule": "negative_phrasing",
                "items": neg_hits,
                "message": "检测到易引发反效果的否定词表述，建议改为正向材质/布光描述",
            }
        )

    # 5. Mode-specific structural checks
    lower_masked = masked.lower()
    if mode == "edit":
        if not any(k in lower_masked for k in KEEP_CLAUSE_KEYWORDS):
            errors.append(
                {
                    "rule": "missing_keep_clause",
                    "message": "局部编辑模式（mode=edit）缺少 Keep Clause（明确锁定未点名区域、透视、原标与件数不变）",
                }
            )
    elif mode == "white-bg":
        if not any(k in lower_masked for k in ("#ffffff", "纯白", "pure white")):
            warnings.append(
                {
                    "rule": "missing_pure_white_spec",
                    "message": "白底模式建议显式声明外缘纯白收口 #FFFFFF 与柔和自然接触影",
                }
            )

    # 6. Native packaging text preservation warning when prompt asks for no overlay text
    asks_no_text = any(k in lower_masked for k in NO_TEXT_TRIGGERS)
    preserves_native = any(
        k in lower_masked
        for k in ("原物", "铭牌", "刻字", "原标", "native", "engraving", "nameplate", "printed text")
    )
    if asks_no_text and not preserves_native:
        warnings.append(
            {
                "rule": "missing_native_text_preservation",
                "message": "提示词要求无文字/无叠加字，但未声明保留产品本体固有铭牌/刻字，模型可能误擦除原物标识",
                "recommended_addition": NATIVE_TEXT_PRESERVE_SNIPPET,
            }
        )

    sanitized = None
    if auto_fix:
        fixed = masked
        for w in leaks:
            fixed = _remove_term(fixed, w)
        fixed = re.sub(r"[ \t]{2,}", " ", fixed).strip()
        if asks_no_text and not preserves_native:
            fixed = f"{fixed}\n{NATIVE_TEXT_PRESERVE_SNIPPET}"
        sanitized = _restore_protected(fixed, mapping)

    result = {
        "pass": not errors,
        "mode": mode,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
        "protected_phrases": protected_list,
    }
    if auto_fix:
        result["sanitized_prompt"] = sanitized
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="发图前提示词预检与合规净化工具")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--text", help="直接传入提示词文本")
    src.add_argument("--file", type=Path, help="从 UTF-8 文本文件读取提示词")
    parser.add_argument(
        "--mode",
        choices=("generate", "edit", "white-bg"),
        default="generate",
        help="检查模式：generate（整张直出）/ edit（局部改图必查 Keep Clause）/ white-bg（纯白底母图）",
    )
    parser.add_argument(
        "--protected",
        nargs="*",
        default=[],
        help="用户明确指定的受保护原词（品牌名/型号/指定文案），跳过平台与违禁词过滤",
    )
    parser.add_argument("--fix", action="store_true", help="输出自动净化后的提示词（移除平台/UI泄露词并补充原生刻字保护）")
    args = parser.parse_args(argv)

    try:
        prompt = args.text if args.text is not None else args.file.read_text(encoding="utf-8")
    except OSError as exc:
        print(json.dumps({"pass": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1

    res = lint_prompt(prompt, mode=args.mode, protected=args.protected, auto_fix=args.fix)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
