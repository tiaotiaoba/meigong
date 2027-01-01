"""放行检查。把「参数逐格对照、比例实测、UV 检视、独审原文」绑定到成图哈希。

三步：
  release_check.py init  --out work/任务/release.json 成图或目录...     生成待填清单
  （填 params / ratio / review；坐标用成图像素）
  release_check.py prep  work/任务/release.json                     出 UV 检视图与量线图
  release_check.py check work/任务/release.json                     判定 PASS / FAIL / 待验

本工具只核对证据是否齐全、数字是否一致、文件有没有在审后变过，不能证明审图员真的看过图。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageEnhance, ImageOps

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}


def load_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_json(path: Path, data: Any) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def setup_utf8_io() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

UV_BRIGHTNESS = 1.55
UV_CONTRAST = 1.35
DEFAULT_TOLERANCE = 0.05
MAX_TOLERANCE = 0.10


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _norm(value: Any) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(value))).casefold()


def _resolve(base: Path, raw: str) -> Path:
    p = Path(raw).expanduser()
    return p if p.is_absolute() else base / p


def _segment(raw: Any) -> float | None:
    """[x0, y0, x1, y1] 线段的像素长度；格式不对返回 None。"""
    if not isinstance(raw, list) or len(raw) != 4:
        return None
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in raw):
        return None
    length = math.hypot(raw[2] - raw[0], raw[3] - raw[1])
    return length if length > 0 else None


def _positive(raw: Any) -> float | None:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool) and raw > 0:
        return float(raw)
    return None


def init_manifest(out: Path, inputs: list[str]) -> dict[str, Any]:
    if out.exists():
        raise FileExistsError(f"清单已存在，请换文件名：{out}")
    files: list[Path] = []
    for raw in inputs:
        p = Path(raw).expanduser().resolve()
        if p.is_dir():
            files += sorted(f for f in p.iterdir() if f.suffix.lower() in IMAGE_EXTS)
        elif p.is_file() and p.suffix.lower() in IMAGE_EXTS:
            files.append(p)
        else:
            raise FileNotFoundError(f"不是图片或目录：{p}")
    files = list(dict.fromkeys(files))
    if not files:
        raise ValueError("没有找到图片")
    data = {
        "schema_version": "1.0",
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "images": [
            {
                "file": str(f),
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


def prep_manifest(path: Path) -> dict[str, Any]:
    data = load_json(path)
    evidence = path.parent / f"{path.stem}-evidence"
    evidence.mkdir(parents=True, exist_ok=True)
    made = []
    for idx, item in enumerate(data["images"], 1):
        src = _resolve(path.parent, item["file"])
        digest = sha256_file(src)
        tag = f"{idx:02d}-{digest[:8]}"
        with Image.open(src) as im:
            rgb = ImageOps.exif_transpose(im).convert("RGB")
        uv = ImageEnhance.Contrast(ImageEnhance.Brightness(rgb).enhance(UV_BRIGHTNESS)).enhance(UV_CONTRAST)
        uv_path = evidence / f"{tag}-uv.jpg"
        uv.save(uv_path, quality=92)
        item["evidence"] = {"image_sha256": digest, "uv": str(uv_path)}
        ratio = item.get("ratio") or {}
        lines = [(k, ratio.get(k)) for k in ("length_px", "width_px") if _segment(ratio.get(k))]
        if lines:
            vis = rgb.copy()
            draw = ImageDraw.Draw(vis)
            stroke = max(3, vis.width // 400)
            for key, seg in lines:
                draw.line(seg, fill="#ff2020" if key == "length_px" else "#00c8ff", width=stroke)
            ruler = evidence / f"{tag}-measure.jpg"
            vis.save(ruler, quality=92)
            item["evidence"]["measure"] = str(ruler)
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
    item: dict[str, Any], base: Path, fails: list[str], pending: list[str]
) -> tuple[str, float, float] | None:
    if len(_text(item.get("ratio_none"))) >= 6:
        return None
    r = item.get("ratio") or {}
    mm = _positive(r.get("length_mm")), _positive(r.get("width_mm"))
    px = _segment(r.get("length_px")), _segment(r.get("width_px"))
    if None in mm or None in px or not _text(r.get("basis")):
        pending.append("缺比例实测（不适用时在 ratio_none 写明原因）")
        return None
    tol = _positive(r.get("tolerance")) or DEFAULT_TOLERANCE
    if tol > MAX_TOLERANCE:
        pending.append(f"比例容差 {tol:.0%} 超过上限 {MAX_TOLERANCE:.0%}")
        tol = MAX_TOLERANCE
    expected, measured = mm[0] / mm[1], px[0] / px[1]
    error = measured / expected - 1
    item["ratio_result"] = {
        "expected": round(expected, 2), "measured": round(measured, 2), "error": round(error, 4)
    }
    if abs(error) > tol:
        fails.append(f"长宽比画面 {measured:.2f}，依据 {expected:.2f}，偏差 {error:+.0%}")
    raw_measure = _text((item.get("evidence") or {}).get("measure"))
    if not raw_measure or not _resolve(base, raw_measure).is_file():
        pending.append("缺量线图，请重跑 prep")
    group = _text(r.get("scale_group"))
    if group:
        return group, px[0] / mm[0], tol
    if len(_text(r.get("scale_note"))) < 6:
        pending.append("没说明同系列是否同一比例尺（填 scale_group 或 scale_note）")
    return None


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
    if src.name not in body and src.stem not in body:
        pending.append("独审原文里没有这张图的文件名")


def check_manifest(path: Path) -> tuple[int, dict[str, Any]]:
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
        ev = item.get("evidence") or {}
        raw_uv = _text(ev.get("uv"))
        uv_ok = bool(raw_uv) and _resolve(base, raw_uv).is_file()
        if ev.get("image_sha256") != digest or not uv_ok:
            pending.append("缺当前版本的 UV 检视图，请重跑 prep")
        _check_params(item, base, fails, pending)
        scale = _check_ratio(item, base, fails, pending)
        if "ratio_result" in item:
            res["ratio"] = item["ratio_result"]
        if scale:
            groups.setdefault(scale[0], []).append((res, scale[1], scale[2]))
        _check_review(item, base, src, digest, fails, pending)
    for name, members in groups.items():
        scales = sorted(m[1] for m in members)
        mid = scales[len(scales) // 2]
        for res, scale, tol in members:
            if abs(scale / mid - 1) > tol:
                res["fails"].append(f"比例尺与同组「{name}」不一致，偏差 {scale / mid - 1:+.0%}")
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
    save_json(path.with_name(f"{path.stem}-result.json"), report)
    return {"PASS": 0, "FAIL": 1, "待验": 2}[verdict], report


def _matches_selector(item: dict[str, Any], prev_base: Path, selector: str) -> bool:
    sel = selector.strip()
    if not sel:
        return False
    src = _resolve(prev_base, item["file"])
    return sel in {item["file"], str(src), src.name, src.stem, _text(item.get("sku"))}


def revise_manifest(
    prev_path: Path,
    out_path: Path,
    reason: str,
    replacements: list[str] | None = None,
    force_review: list[str] | None = None,
) -> dict[str, Any]:
    """增量返修：基于历史清单生成新版本，未改且哈希一致的图自动复用已有证据与独审结论，绝不覆盖旧清单。"""
    prev_path = prev_path.resolve()
    out_path = out_path.resolve()
    if out_path.exists():
        raise FileExistsError(f"新版清单已存在，为防覆盖历史记录请换文件名：{out_path}")
    if not _text(reason):
        raise ValueError("增量返修必须说明 --reason")

    prev_data = load_json(prev_path)
    prev_base = prev_path.parent

    replace_pairs: list[tuple[str, Path]] = []
    for raw in replacements or []:
        if "=" not in raw:
            raise ValueError(f"--replace 格式须为 旧图或SKU=新图路径：{raw}")
        old_sel, new_raw = raw.split("=", 1)
        new_p = Path(new_raw.strip()).expanduser().resolve()
        if not new_p.is_file():
            raise FileNotFoundError(f"替换新图不存在：{new_p}")
        replace_pairs.append((old_sel.strip(), new_p))

    forced = [s.strip() for s in (force_review or []) if s.strip()]
    new_images: list[dict[str, Any]] = []
    reused_files: list[str] = []
    changed_files: list[str] = []

    for orig_item in prev_data.get("images", []):
        item = json.loads(json.dumps(orig_item))
        item.pop("ratio_result", None)

        # Normalize paths from prev manifest to absolute so the revised manifest works from any directory
        src_abs = _resolve(prev_base, item["file"]).resolve()
        item["file"] = str(src_abs)
        for row in item.get("params") or []:
            src_ref = _text(row.get("source"))
            if src_ref:
                parts = src_ref.split("#", 1)
                abs_doc = _resolve(prev_base, parts[0]).resolve()
                row["source"] = f"{abs_doc}#{parts[1]}" if len(parts) == 2 else str(abs_doc)

        replaced_to: Path | None = None
        for old_sel, new_p in replace_pairs:
            if _matches_selector(orig_item, prev_base, old_sel):
                replaced_to = new_p
                break

        is_forced = any(_matches_selector(orig_item, prev_base, sel) for sel in forced)

        if replaced_to is not None:
            item["file"] = str(replaced_to)
            item.pop("evidence", None)
            item["review"] = {"reviewer": "", "report": "", "verdict": "", "image_sha256": ""}
            item["reused_from_prev"] = False
            changed_files.append(replaced_to.name)
            new_images.append(item)
            continue

        can_reuse = False
        if not is_forced and src_abs.is_file():
            cur_digest = sha256_file(src_abs)
            ev = item.get("evidence") or {}
            rev = item.get("review") or {}
            raw_uv = _text(ev.get("uv"))
            uv_abs = _resolve(prev_base, raw_uv).resolve() if raw_uv else None
            raw_rep = _text(rev.get("report"))
            rep_abs = _resolve(prev_base, raw_rep).resolve() if raw_rep else None
            if (
                ev.get("image_sha256") == cur_digest
                and uv_abs is not None
                and uv_abs.is_file()
                and rev.get("image_sha256") == cur_digest
                and _text(rev.get("verdict")).upper() == "PASS"
                and rep_abs is not None
                and rep_abs.is_file()
            ):
                ev["uv"] = str(uv_abs)
                raw_meas = _text(ev.get("measure"))
                if raw_meas:
                    meas_abs = _resolve(prev_base, raw_meas).resolve()
                    if meas_abs.is_file():
                        ev["measure"] = str(meas_abs)
                rev["report"] = str(rep_abs)
                item["reused_from_prev"] = True
                can_reuse = True
                reused_files.append(src_abs.name)

        if not can_reuse:
            item.pop("evidence", None)
            item["review"] = {"reviewer": "", "report": "", "verdict": "", "image_sha256": ""}
            item["reused_from_prev"] = False
            changed_files.append(src_abs.name)

        new_images.append(item)

    revised = {
        "schema_version": prev_data.get("schema_version", "1.0"),
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "revised_from": str(prev_path),
        "revise_reason": reason.strip(),
        "images": new_images,
    }
    save_json(out_path, revised)
    return {
        "manifest": str(out_path),
        "revised_from": str(prev_path),
        "reason": reason.strip(),
        "total": len(new_images),
        "reused_count": len(reused_files),
        "changed_count": len(changed_files),
        "reused_files": reused_files,
        "changed_files": changed_files,
    }


def main(argv: list[str] | None = None) -> int:
    setup_utf8_io()
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_init = sub.add_parser("init", help="从成图生成待填清单")
    p_init.add_argument("--out", type=Path, required=True)
    p_init.add_argument("images", nargs="+")

    p_rev = sub.add_parser("revise", help="基于历史清单增量返修（未改图自动复用证据与独审结论）")
    p_rev.add_argument("--prev", type=Path, required=True, help="上一版 release.json")
    p_rev.add_argument("--out", type=Path, required=True, help="新版清单输出路径（不覆盖旧版）")
    p_rev.add_argument("--reason", required=True, help="本轮局部返修原因")
    p_rev.add_argument("--replace", action="append", default=[], help="替换成图，格式：旧文件名或SKU=新图路径（可多次）")
    p_rev.add_argument("--force-review", action="append", default=[], help="强制重审未改图（文件名或SKU，可多次）")

    for name, text in (
        ("prep", "生成 UV 检视图与量线图"),
        ("check", "判定 PASS / FAIL / 待验"),
        ("report", "生成交互式 HTML 视觉验收看板"),
    ):
        p = sub.add_parser(name, help=text)
        p.add_argument("manifest", type=Path)
        if name == "report":
            p.add_argument("--out", type=Path, help="输出 HTML 看板路径")
            p.add_argument("--no-embed", action="store_true", help="使用文件引用而不内嵌图片")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "init":
            code, res = 0, init_manifest(args.out.resolve(), args.images)
        elif args.cmd == "revise":
            code, res = 0, revise_manifest(
                args.prev,
                args.out,
                reason=args.reason,
                replacements=args.replace,
                force_review=args.force_review,
            )
        elif args.cmd == "prep":
            code, res = 0, prep_manifest(args.manifest.resolve())
        elif args.cmd == "report":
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
