"""放行检查。把「参数逐格对照、比例实测、UV 检视、独审原文」绑定到成图哈希。

完整两段式流程（四步 CLI）：
  1) release_check.py init   --out work/任务/release.json [--relative] 成图或目录...   生成待填清单
  2) release_check.py prep   work/任务/release.json                                   首轮出 UV 检视图与 SHA-256
     （填写 params / ratio 四元像素坐标 [x0,y0,x1,y1] / 保存独审原文文件并填入 review.image_sha256）
     再次运行 release_check.py prep work/任务/release.json                            生成带量线的 measure 图
  3) release_check.py check  work/任务/release.json                                   判定 PASS / FAIL / 待验
  4) release_check.py report work/任务/release.json [--out ...] [--no-embed]          生成交互式 HTML 验收看板

本工具只核对证据是否齐全、数字与单位词头是否一致、文件有没有在审后变过，不能证明审图员真的看过图。
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageOps

try:
    from ._common import (
        IMAGE_EXTS,
        UV_BRIGHTNESS,
        UV_CONTRAST,
        collect_images,
        load_json,
        render_uv_image,
        resolve_path as _resolve,
        save_json,
        setup_utf8_io,
        sha256_file,
    )
except ImportError:
    _dir = str(Path(__file__).resolve().parent)
    if _dir not in sys.path:
        sys.path.insert(0, _dir)
    from _common import (
        IMAGE_EXTS,
        UV_BRIGHTNESS,
        UV_CONTRAST,
        collect_images,
        load_json,
        render_uv_image,
        resolve_path as _resolve,
        save_json,
        setup_utf8_io,
        sha256_file,
    )

# Explicitly re-exported for test/caller compatibility
__all__ = [
    "IMAGE_EXTS",
    "UV_BRIGHTNESS",
    "UV_CONTRAST",
    "DEFAULT_TOLERANCE",
    "MAX_TOLERANCE",
    "load_json",
    "save_json",
    "sha256_file",
    "setup_utf8_io",
    "init_manifest",
    "prep_manifest",
    "check_manifest",
    "main",
]

DEFAULT_TOLERANCE = 0.05
MAX_TOLERANCE = 0.10

_VULGAR_FRACTIONS = {
    "¼": "1/4",
    "½": "1/2",
    "¾": "3/4",
    "⅛": "1/8",
    "⅜": "3/8",
    "⅝": "5/8",
    "⅞": "7/8",
}

_SI_BASE_UNITS = r"(?:Pa|pa|A|V|W|Hz|hz|Ω|ohm|J|N|F|H|S|bar)(?![A-Za-z])"
_SI_PREFIX_RE = re.compile(rf"([mMpP])({_SI_BASE_UNITS})")
_SI_SENTINELS = {
    "M": "[MEGA]",
    "m": "[MILLI]",
    "P": "[PETA]",
    "p": "[PICO]",
}


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _norm(value: Any) -> str:
    """Normalize whitespace/formatting while preserving SI prefix case (m != M, p != P), fractions, and exponents."""
    s = str(value)
    for frac, ascii_frac in _VULGAR_FRACTIONS.items():
        s = s.replace(frac, ascii_frac)
    s = s.replace("\u2044", "/").replace("²", "^2").replace("³", "^3")
    s = unicodedata.normalize("NFKC", s)
    s = s.replace("℃", "°C").replace("℉", "°F").replace("μ", "u").replace("µ", "u").replace("Ω", "Ω")
    s = re.sub(r"\s+", "", s)
    # Protect case-sensitive SI prefixes before casefolding
    s = _SI_PREFIX_RE.sub(lambda m: f"{_SI_SENTINELS[m.group(1)]}{m.group(2)}", s)
    return s.casefold()


def _segment(raw: Any, bounds: tuple[int, int] | None = None) -> tuple[float | None, bool]:
    """Return (pixel_length, out_of_bounds). Format errors return (None, False)."""
    if not isinstance(raw, list) or len(raw) != 4:
        return None, False
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in raw):
        return None, False
    x0, y0, x1, y1 = raw
    if bounds is not None:
        w, h = bounds
        if not (0 <= x0 <= w and 0 <= x1 <= w and 0 <= y0 <= h and 0 <= y1 <= h):
            return None, True
    length = math.hypot(x1 - x0, y1 - y0)
    return (length, False) if length > 0 else (None, False)


def _positive(raw: Any) -> float | None:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool) and raw > 0:
        return float(raw)
    return None


def _rel_or_abs(target: Path, base: Path, relative: bool) -> str:
    if not relative:
        return str(target)
    try:
        return target.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return str(target)


def init_manifest(out: Path, inputs: list[str], *, relative: bool = False) -> dict[str, Any]:
    if out.exists():
        raise FileExistsError(f"清单已存在，请换文件名：{out}")
    files = collect_images(inputs, strict_missing=True)
    if not files:
        raise ValueError("没有找到图片")
    base = out.resolve().parent
    data = {
        "schema_version": "1.1",
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "images": [
            {
                "file": _rel_or_abs(f, base, relative),
                "sku": "",
                "params": [
                    {"field": "", "on_image": "", "source_value": "", "source": ""}
                ],
                "params_none": "",
                "ratio": {
                    "basis": "",
                    "length_mm": None,
                    "width_mm": None,
                    "length_px": [],
                    "width_px": [],
                    "tolerance": DEFAULT_TOLERANCE,
                    "scale_group": "",
                    "scale_note": "",
                },
                "ratio_none": "",
                "review": {"reviewer": "", "report": "", "verdict": "", "image_sha256": ""},
            }
            for f in files
        ],
    }
    save_json(out, data)
    return {"manifest": str(out), "images": len(files)}


def prep_manifest(path: Path, *, relative: bool = False) -> dict[str, Any]:
    data = load_json(path)
    base = path.parent
    evidence = base / f"{path.stem}-evidence"
    evidence.mkdir(parents=True, exist_ok=True)
    made = []
    for idx, item in enumerate(data["images"], 1):
        src = _resolve(base, item["file"])
        digest = sha256_file(src)
        tag = f"{idx:02d}-{digest[:8]}"
        with Image.open(src) as im:
            rgb = ImageOps.exif_transpose(im).convert("RGB")
        uv = render_uv_image(rgb)
        uv_path = evidence / f"{tag}-uv.jpg"
        uv.save(uv_path, quality=92)
        item["evidence"] = {
            "image_sha256": digest,
            "uv": _rel_or_abs(uv_path, base, relative),
        }
        ratio = item.get("ratio") or {}
        lines = [
            (k, ratio.get(k))
            for k in ("length_px", "width_px")
            if _segment(ratio.get(k), rgb.size)[0] is not None
        ]
        if lines:
            vis = rgb.copy()
            draw = ImageDraw.Draw(vis)
            stroke = max(3, vis.width // 400)
            for key, seg in lines:
                draw.line(seg, fill="#ff2020" if key == "length_px" else "#00c8ff", width=stroke)
            ruler = evidence / f"{tag}-measure.jpg"
            vis.save(ruler, quality=92)
            item["evidence"]["measure"] = _rel_or_abs(ruler, base, relative)
        made.append(item["evidence"])
    save_json(path, data)
    return {"evidence_dir": str(evidence), "images": len(made)}


def _check_params(item: dict[str, Any], base: Path, fails: list[str], pending: list[str]) -> None:
    if len(_text(item.get("params_none"))) >= 6:
        return
    rows = item.get("params")
    if not isinstance(rows, list) or not rows:
        pending.append("缺参数对照（画面无参数时在 params_none 写明原因）")
        return
    for n, row in enumerate(rows, 1):
        name = _text(row.get("field")) or f"第 {n} 行"
        on_image, expected, source = row.get("on_image"), row.get("source_value"), _text(row.get("source"))
        if on_image in (None, "") or expected in (None, "") or not source:
            pending.append(f"参数「{name}」没填全")
            continue
        if not _resolve(base, source.split("#", 1)[0]).is_file():
            pending.append(f"参数「{name}」的依据文件不存在：{source}")
        if _norm(on_image) != _norm(expected):
            fails.append(f"参数「{name}」画面为 {on_image}，依据为 {expected}")
        if _text(row.get("conflict")) and not _text(row.get("decision")):
            pending.append(f"参数「{name}」来源冲突未裁定：{row['conflict']}")


def _check_ratio(
    item: dict[str, Any],
    base: Path,
    bounds: tuple[int, int],
    fails: list[str],
    pending: list[str],
) -> tuple[str, float, float] | None:
    if len(_text(item.get("ratio_none"))) >= 6:
        return None
    r = item.get("ratio") or {}
    mm = _positive(r.get("length_mm")), _positive(r.get("width_mm"))
    len_px, len_oob = _segment(r.get("length_px"), bounds)
    wid_px, wid_oob = _segment(r.get("width_px"), bounds)
    if len_oob or wid_oob:
        fails.append(f"比例量线坐标超出图片尺寸范围 {bounds[0]}x{bounds[1]}")
        return None
    if None in mm or len_px is None or wid_px is None or not _text(r.get("basis")):
        pending.append("缺比例实测（不适用时在 ratio_none 写明原因）")
        return None
    tol = _positive(r.get("tolerance")) or DEFAULT_TOLERANCE
    if tol > MAX_TOLERANCE:
        pending.append(f"比例容差 {tol:.0%} 超过上限 {MAX_TOLERANCE:.0%}")
        tol = MAX_TOLERANCE
    expected, measured = mm[0] / mm[1], len_px / wid_px
    error = measured / expected - 1
    item["ratio_result"] = {
        "expected": round(expected, 2),
        "measured": round(measured, 2),
        "error": round(error, 4),
    }
    if abs(error) > tol:
        fails.append(f"长宽比画面 {measured:.2f}，依据 {expected:.2f}，偏差 {error:+.0%}")
    meas_raw = _text((item.get("evidence") or {}).get("measure"))
    if not meas_raw or not _resolve(base, meas_raw).is_file():
        pending.append("缺量线图，请重跑 prep")
    group = _text(r.get("scale_group"))
    if group:
        return group, len_px / mm[0], tol
    if len(_text(r.get("scale_note"))) < 6:
        pending.append("没说明同系列是否同一比例尺（填 scale_group 或 scale_note）")
    return None


def _report_mentions_image(body: str, src: Path) -> bool:
    if src.name in body:
        return True
    # Avoid false matches on short stems like "A.png" matching "PASS" or "1.png" matching "v1"
    if len(src.stem) >= 4:
        return re.search(rf"(?<![A-Za-z0-9_\-]){re.escape(src.stem)}(?![A-Za-z0-9_\-])", body) is not None
    return False


def _check_review(
    item: dict[str, Any], base: Path, src: Path, digest: str, fails: list[str], pending: list[str]
) -> None:
    review = item.get("review") or {}
    verdict = _text(review.get("verdict")).upper()
    if verdict == "FAIL":
        fails.append("独审结论为 FAIL")
    elif verdict != "PASS":
        pending.append("缺独审结论")
    if not _text(review.get("reviewer")):
        pending.append("缺独审代理标识")
    if review.get("image_sha256") != digest:
        pending.append("独审对应的不是当前这版图")
    raw = _text(review.get("report"))
    report = _resolve(base, raw) if raw else None
    if report is None or not report.is_file():
        pending.append("缺独审原文文件")
        return
    body = report.read_text(encoding="utf-8-sig", errors="replace")
    if not _report_mentions_image(body, src):
        pending.append("独审原文里没有这张图的文件名")


def check_manifest(path: Path, *, write_result: bool = True) -> tuple[int, dict[str, Any]]:
    data = load_json(path)
    base = path.parent
    results: list[dict[str, Any]] = []
    groups: dict[str, list[tuple[dict[str, Any], float, float]]] = {}
    for item in data.get("images", []):
        fails: list[str] = []
        pending: list[str] = []
        src = _resolve(base, item["file"])
        res = {"file": src.name, "sku": item.get("sku", ""), "fails": fails, "pending": pending}
        results.append(res)
        if not src.is_file():
            fails.append("成图不存在")
            continue
        digest = sha256_file(src)
        with Image.open(src) as im:
            bounds = ImageOps.exif_transpose(im).size
        ev = item.get("evidence") or {}
        uv_raw = _text(ev.get("uv"))
        if ev.get("image_sha256") != digest or not uv_raw or not _resolve(base, uv_raw).is_file():
            pending.append("缺当前版本的 UV 检视图，请重跑 prep")
        _check_params(item, base, fails, pending)
        scale = _check_ratio(item, base, bounds, fails, pending)
        if "ratio_result" in item:
            res["ratio"] = item["ratio_result"]
        if scale:
            groups.setdefault(scale[0], []).append((res, scale[1], scale[2]))
        _check_review(item, base, src, digest, fails, pending)

    for name, members in groups.items():
        scales = sorted(m[1] for m in members)
        mid = float(statistics.median(scales))
        min_s, max_s = scales[0], scales[-1]
        for res, scale, tol in members:
            dev = scale / mid - 1
            if abs(dev) > tol:
                res["fails"].append(f"比例尺与同组「{name}」不一致，偏差 {dev:+.1%}")
            elif len(scales) >= 2 and (max_s / min_s - 1) > tol and scale in (min_s, max_s):
                spread = max_s / min_s - 1
                res["fails"].append(
                    f"比例尺与同组「{name}」极差 {spread:+.1%} 超过容差 {tol:.0%}"
                )

    for res in results:
        res["status"] = "FAIL" if res["fails"] else "待验" if res["pending"] else "PASS"
    count = {s: sum(r["status"] == s for r in results) for s in ("PASS", "FAIL", "待验")}
    verdict = "FAIL" if count["FAIL"] else "待验" if count["待验"] or not results else "PASS"
    report = {
        "checked_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "manifest": str(path),
        "verdict": verdict,
        "count": count,
        "note": "只核对证据与数字，不替代看图；店主验收另记",
        "images": results,
    }
    if write_result:
        save_json(path.with_name(f"{path.stem}-result.json"), report)
    return {"PASS": 0, "FAIL": 1, "待验": 2}[verdict], report


def main(argv: list[str] | None = None) -> int:
    setup_utf8_io()
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_init = sub.add_parser("init", help="从成图生成待填清单")
    p_init.add_argument("--out", type=Path, required=True)
    p_init.add_argument("--relative", action="store_true", help="将图片路径写成相对清单目录的路径（便于跨机共享）")
    p_init.add_argument("images", nargs="+")

    p_prep = sub.add_parser("prep", help="生成 UV 检视图与量线图")
    p_prep.add_argument("manifest", type=Path)
    p_prep.add_argument("--relative", action="store_true", help="将证据图路径写成相对清单目录的路径")

    p_check = sub.add_parser("check", help="判定 PASS / FAIL / 待验")
    p_check.add_argument("manifest", type=Path)

    p_rep = sub.add_parser("report", help="生成交互式 HTML 视觉验收看板")
    p_rep.add_argument("manifest", type=Path)
    p_rep.add_argument("--out", type=Path, help="输出 HTML 看板路径")
    p_rep.add_argument("--no-embed", action="store_true", help="使用 URL 编码相对路径引用图片而不内嵌 Base64")

    args = parser.parse_args(argv)
    try:
        if args.cmd == "init":
            code, res = 0, init_manifest(args.out.resolve(), args.images, relative=args.relative)
        elif args.cmd == "prep":
            code, res = 0, prep_manifest(args.manifest.resolve(), relative=args.relative)
        elif args.cmd == "report":
            if __package__:
                from . import qa_dashboard
            else:
                script_dir = str(Path(__file__).resolve().parent)
                if script_dir not in sys.path:
                    sys.path.insert(0, script_dir)
                import qa_dashboard

            code, res = 0, qa_dashboard.render_dashboard(
                args.manifest.resolve(), args.out, embed=not args.no_embed
            )
        else:
            code, res = check_manifest(args.manifest.resolve())
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(json.dumps({"verdict": "待验", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
