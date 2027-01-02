"""电商与工业品图交付前机械检查、白底纯度检验、UV 提亮检视与并排对比图生成。

用法：
  python check_image.py <待审图片> [--size 1440x1440] [--min-size 1200x1200] [--transparent]
                        [--white-bg] [--white-min-ratio 0.96] [--fill-range 0.35:0.90]
                        [--uv-out qa/uv.jpg]
                        [--like <同尺寸底图>] [--lock-mask <二值掩膜>]
                        [--ref <实拍参考图>] [--side-by-side <输出对比图.png>]
"""
from __future__ import annotations

import argparse
import json
import sys
from functools import reduce
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageOps, ImageStat

try:
    from ._common import (
        UV_BRIGHTNESS,
        UV_CONTRAST,
        composite_to_rgb,
        has_non_opaque_alpha,
        load_font,
        render_uv_image,
    )
except ImportError:
    _dir = str(Path(__file__).resolve().parent)
    if _dir not in sys.path:
        sys.path.insert(0, _dir)
    from _common import (
        UV_BRIGHTNESS,
        UV_CONTRAST,
        composite_to_rgb,
        has_non_opaque_alpha,
        load_font,
        render_uv_image,
    )


def parse_wh(spec: str) -> tuple[int, int]:
    w_s, h_s = spec.lower().split("x")
    return int(w_s), int(h_s)


def parse_range(spec: str) -> tuple[float, float]:
    lo_s, hi_s = spec.split(":")
    lo, hi = float(lo_s), float(hi_s)
    if not (0.0 <= lo <= hi <= 1.0):
        raise ValueError(f"无效比例区间：{spec}")
    return lo, hi


def analyze_white_bg(image: Image.Image, white_threshold: int = 250) -> dict:
    """Inspect transparency, perimeter whiteness purity, corner uniformity, and per-channel subject bbox."""
    has_trans, opaque_ratio = has_non_opaque_alpha(image)
    rgb = composite_to_rgb(image, bg_color="#FFFFFF")
    w, h = rgb.size
    px = rgb.load()

    border_px = max(2, min(w, h) // 100)
    border_total = 0
    border_white = 0
    border_min = 255

    for x in range(w):
        for y in list(range(border_px)) + list(range(max(border_px, h - border_px), h)):
            r, g, b = px[x, y]
            m = min(r, g, b)
            border_total += 1
            if m >= white_threshold:
                border_white += 1
            if m < border_min:
                border_min = m
    for y in range(border_px, max(border_px, h - border_px)):
        for x in list(range(border_px)) + list(range(max(border_px, w - border_px), w)):
            r, g, b = px[x, y]
            m = min(r, g, b)
            border_total += 1
            if m >= white_threshold:
                border_white += 1
            if m < border_min:
                border_min = m

    corners = [px[0, 0], px[w - 1, 0], px[0, h - 1], px[w - 1, h - 1]]
    corners_pure = all(min(c) >= white_threshold for c in corners)

    # Subject bounding box: pixels below 245 in ANY RGB channel (max channel diff > 10)
    white_bg = Image.new("RGB", rgb.size, (255, 255, 255))
    diff_rgb = ImageChops.difference(white_bg, rgb)
    max_ch = reduce(ImageChops.lighter, diff_rgb.split())
    mask = max_ch.point(lambda v: 255 if v > 10 else 0)
    bbox = mask.getbbox()
    if bbox:
        bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
        bbox_area_ratio = (bw * bh) / float(w * h)
        max_dim_ratio = max(bw / float(w), bh / float(h))
        margins = {
            "left": round(bbox[0] / float(w), 4),
            "top": round(bbox[1] / float(h), 4),
            "right": round((w - bbox[2]) / float(w), 4),
            "bottom": round((h - bbox[3]) / float(h), 4),
        }
    else:
        bbox_area_ratio = 0.0
        max_dim_ratio = 0.0
        margins = {"left": 1.0, "top": 1.0, "right": 1.0, "bottom": 1.0}

    return {
        "has_transparency": has_trans,
        "opaque_ratio": opaque_ratio,
        "border_white_ratio": round(border_white / max(1, border_total), 4),
        "border_min_channel": border_min,
        "corners_pure_white": corners_pure,
        "subject_bbox": list(bbox) if bbox else None,
        "subject_bbox_area_ratio": round(bbox_area_ratio, 4),
        "subject_max_dim_ratio": round(max_dim_ratio, 4),
        "margins": margins,
    }


def make_uv_preview(image: Image.Image, dst_path: Path) -> dict:
    rgb = composite_to_rgb(image, bg_color="#FFFFFF")
    uv = render_uv_image(rgb)
    if dst_path.exists():
        raise FileExistsError(f"UV 检视图已存在，请另选输出路径：{dst_path}")
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    uv.save(dst_path, quality=92)
    stat = ImageStat.Stat(uv.convert("L"))
    return {
        "uv_image": str(dst_path),
        "uv_luma_mean": round(stat.mean[0], 2),
        "uv_luma_stddev": round(stat.stddev[0], 2),
    }


def make_side_by_side(ref_path: Path, out_path: Path, dst_path: Path, height: int = 900) -> str:
    ims = []
    for p in (ref_path, out_path):
        with Image.open(p) as src:
            rgb = composite_to_rgb(ImageOps.exif_transpose(src), bg_color="#FFFFFF")
            new_w = max(1, round(rgb.width * height / rgb.height))
            ims.append(
                (p.name, f"{rgb.width}x{rgb.height}", rgb.resize((new_w, height), Image.Resampling.LANCZOS))
            )
    canvas_w = sum(item[2].width for item in ims) + 30
    canvas = Image.new("RGB", (canvas_w, height + 48), "white")
    draw = ImageDraw.Draw(canvas)
    font = load_font(20)
    x = 10
    for idx, (_name, orig_sz, im) in enumerate(ims):
        canvas.paste(im, (x, 42))
        label = ("Reference" if idx == 0 else "Candidate") + f" ({orig_sz})"
        draw.text((x, 10), label, fill="black", font=font)
        x += im.width + 10
    if dst_path.exists():
        raise FileExistsError("对照图已存在，请另选输出路径")
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(dst_path)
    return str(dst_path)


def _run(args: argparse.Namespace) -> int:
    path = Path(args.image)
    if not path.is_file():
        print(
            json.dumps({"image": str(path), "pass": False, "errors": ["文件不存在"]}, ensure_ascii=False)
        )
        return 1

    errors: list[str] = []
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source)
        report: dict = {
            "image": str(path),
            "format": source.format,
            "mode": source.mode,
            "size": f"{image.width}x{image.height}",
        }

    if args.size and report["size"] != args.size.lower():
        errors.append(f"尺寸 {report['size']} 与目标 {args.size} 不符")

    if args.min_size:
        min_w, min_h = parse_wh(args.min_size)
        if image.width < min_w or image.height < min_h:
            errors.append(f"尺寸 {report['size']} 低于最低要求 {args.min_size}")

    if args.transparent:
        if report["format"] not in ("PNG", "WEBP"):
            errors.append("透明图须为 PNG 或 WebP")
        if "A" not in image.getbands():
            errors.append("没有 alpha 通道")
        else:
            alpha = image.getchannel("A")
            histogram = alpha.histogram()
            total = image.width * image.height
            clear, solid = histogram[0], histogram[255]
            report["alpha"] = {
                "transparent": round(clear / total, 4),
                "opaque": round(solid / total, 4),
                "partial": round((total - clear - solid) / total, 4),
            }
            if clear == 0:
                errors.append("没有透明像素（可能是画出来的棋盘格）")
            if solid == 0:
                errors.append("没有完全不透明的像素")

    if args.white_bg:
        wb = analyze_white_bg(image)
        report["white_bg"] = wb
        if wb["has_transparency"]:
            errors.append("检测到透明通道像素（白底母图/主图须为不透明纯白 #FFFFFF 实底，严禁以透明底冒充）")
        if wb["border_white_ratio"] < args.white_min_ratio:
            errors.append(
                f"外缘纯白占比 {wb['border_white_ratio']:.2%} 低于要求 {args.white_min_ratio:.0%}（存在灰边或背景污渍）"
            )
        if not wb["corners_pure_white"]:
            errors.append("四角未完全纯白收口（RGB < 250）")
        if wb["subject_bbox"] is None:
            errors.append("画面近似全白，未检测到产品主体")
        elif args.fill_range:
            lo, hi = parse_range(args.fill_range)
            if not (lo <= wb["subject_max_dim_ratio"] <= hi):
                errors.append(
                    f"主体最大边占幅 {wb['subject_max_dim_ratio']:.2%} 超出范围 [{lo:.0%}, {hi:.0%}]"
                )

    if args.uv_out:
        report["uv"] = make_uv_preview(image, Path(args.uv_out))

    if args.lock_mask and not args.like:
        errors.append("--lock-mask 需要 --like 底图")
    if args.like:
        like_path = Path(args.like)
        if not like_path.is_file():
            errors.append(f"对照底图不存在：{like_path}")
        else:
            with Image.open(like_path) as reference:
                reference = ImageOps.exif_transpose(reference)
                if reference.size != image.size:
                    errors.append(f"尺寸与对照图 {reference.width}x{reference.height} 不一致")
                else:
                    diff = ImageChops.difference(image.convert("RGBA"), reference.convert("RGBA"))
                    delta = reduce(ImageChops.lighter, diff.split())
                    changed = delta.point(lambda value: 255 if value else 0)
                    count = changed.histogram()[255]
                    report["changed_pixels"] = count
                    report["changed_ratio"] = round(count / (image.width * image.height), 8)
                    if args.lock_mask:
                        with Image.open(args.lock_mask) as m:
                            mask = ImageOps.exif_transpose(m)
                        if mask.size != image.size or mask.mode not in ("1", "L"):
                            errors.append("遮罩须与底图同尺寸且为单通道")
                        else:
                            mask = mask.convert("L")
                            hist_m = mask.histogram()
                            if sum(hist_m[1:255]) or not hist_m[0]:
                                errors.append("须为二值遮罩，至少有一个受保护像素")
                            else:
                                leak = ImageChops.subtract(changed, mask).histogram()[255]
                                report["outside_changed_pixels"] = leak
                                if leak:
                                    errors.append(f"保护区有 {leak} 个像素发生变化")

    if args.side_by_side:
        ref_target = Path(args.ref) if args.ref else (Path(args.like) if args.like else None)
        if ref_target is None:
            errors.append("指定 --side-by-side 时须提供 --ref 或 --like")
        elif not ref_target.is_file():
            errors.append(f"并排参考图不存在：{ref_target}")
        else:
            report["side_by_side"] = make_side_by_side(ref_target, path, Path(args.side_by_side))

    report["errors"] = errors
    report["pass"] = not errors
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="电商图交付前机械检查、白底纯度检验与并排对比图生成")
    parser.add_argument("image", help="待检查成品图片路径")
    parser.add_argument("--size", help="精确目标尺寸，如 1440x1440")
    parser.add_argument("--min-size", help="最小尺寸下限，如 1200x1200")
    parser.add_argument("--transparent", action="store_true", help="要求真实透明背景（PNG/WebP alpha）")
    parser.add_argument("--white-bg", action="store_true", help="检查四边纯白纯度、不透明实底与主体占幅（白底母图/Amazon主图）")
    parser.add_argument(
        "--white-min-ratio",
        type=float,
        default=0.96,
        help="配合 --white-bg 使用：外缘纯白像素最低占比，默认 0.96",
    )
    parser.add_argument(
        "--fill-range",
        help="配合 --white-bg 使用：主体最大边占幅区间 lo:hi，如 0.55:0.92",
    )
    parser.add_argument("--uv-out", help="输出 UV 提亮检视图（亮度×1.55 / 对比×1.35）路径")
    parser.add_argument("--like", help="局部编辑对照底图（要求同尺寸并统计像素改动占比）")
    parser.add_argument("--ref", help="实拍参考图（用于生成左实拍右成品并排对比图，允许不同尺寸）")
    parser.add_argument("--side-by-side", help="输出并排对比图路径，如 work/compare.png")
    parser.add_argument(
        "--lock-mask", help="配合 --like 核验允许修改的区域。灰度遮罩白色允许，黑色保护，拒绝中间值"
    )
    args = parser.parse_args(argv)
    try:
        return _run(args)
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        print(json.dumps({"pass": False, "errors": [str(exc)]}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
