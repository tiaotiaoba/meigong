"""400% 微距切片对比与电商平台安全区遮挡模拟工具（Macro Compare & Safe-Zone Overlay）。

两种模式：
1. macro：把成品图（及可选实拍参考图）的指定区域或默认关键网格按 4x 放大拼成微距检视板，用于闸门 B 核对刻字、螺纹、焊口、掩膜接缝。
2. safe-zone：从 visual_matrix.json 动态读取平台安全区（支持 taobao / taobao_tmall / pdd / jd / 1688 / amazon / tiktok / tiktok_shop / douyin / shopify / xhs 等别名，且按画幅自动区分 9:16 竖屏与 1:1 方形），不修改原图。

用法：
  python macro_compare.py macro candidate.png --out qa/macro.png [--ref source.jpg] [--roi 100,120,180,180 ...] [--zoom 4]
  python macro_compare.py safe-zone candidate.png --platform taobao --out qa/safe-taobao.png
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

try:
    from ._common import composite_to_rgb, load_font
    from .meigong_cli import find_matrix_entry, load_visual_matrix
except ImportError:
    _dir = str(Path(__file__).resolve().parent)
    if _dir not in sys.path:
        sys.path.insert(0, _dir)
    from _common import composite_to_rgb, load_font
    from meigong_cli import find_matrix_entry, load_visual_matrix


def parse_roi(spec: str) -> tuple[int, int, int, int]:
    parts = [int(v.strip()) for v in spec.split(",")]
    if len(parts) != 4 or parts[2] <= 0 or parts[3] <= 0:
        raise ValueError(f"ROI 须为 x,y,w,h 且宽高 > 0：{spec}")
    return parts[0], parts[1], parts[2], parts[3]


def default_rois(w: int, h: int) -> list[tuple[str, tuple[int, int, int, int]]]:
    """Default 4 diagnostic crops: center + upper-center + lower-center + center-right."""
    cw, ch = max(32, w // 6), max(32, h // 6)
    return [
        ("Center", ((w - cw) // 2, (h - ch) // 2, cw, ch)),
        ("Top-Mid", ((w - cw) // 2, max(0, h // 6), cw, ch)),
        ("Bottom-Mid", ((w - cw) // 2, min(h - ch, h - h // 6 - ch), cw, ch)),
        ("Right-Mid", (min(w - cw, w - w // 6 - cw), (h - ch) // 2, cw, ch)),
    ]


def build_macro_plate(
    candidate_path: Path,
    out_path: Path,
    ref_path: Path | None = None,
    rois: list[tuple[int, int, int, int]] | None = None,
    zoom: int = 4,
) -> dict:
    if zoom < 2 or zoom > 8:
        raise ValueError("zoom 须在 2–8 之间")
    if out_path.exists():
        raise FileExistsError(f"输出文件已存在，请换路径：{out_path}")

    with Image.open(candidate_path) as raw_c:
        cand = composite_to_rgb(ImageOps.exif_transpose(raw_c), bg_color="#FFFFFF")
    ref = None
    if ref_path:
        with Image.open(ref_path) as raw_r:
            ref = composite_to_rgb(ImageOps.exif_transpose(raw_r), bg_color="#FFFFFF")

    named_rois: list[tuple[str, tuple[int, int, int, int]]]
    if rois:
        named_rois = [(f"ROI #{i + 1}", r) for i, r in enumerate(rois)]
    else:
        named_rois = default_rois(cand.width, cand.height)

    font = load_font(18)
    label_h = 34
    pad = 16
    tile_max = 640

    rows_imgs: list[tuple[str, Image.Image, Image.Image | None]] = []
    for name, (x, y, rw, rh) in named_rois:
        x0 = max(0, min(x, cand.width - 1))
        y0 = max(0, min(y, cand.height - 1))
        x1 = max(x0 + 1, min(x0 + rw, cand.width))
        y1 = max(y0 + 1, min(y0 + rh, cand.height))
        crop_c = cand.crop((x0, y0, x1, y1))
        tw = min(tile_max, crop_c.width * zoom)
        th = min(tile_max, crop_c.height * zoom)
        zoom_c = crop_c.resize((tw, th), Image.Resampling.NEAREST)

        zoom_r = None
        if ref is not None:
            rx0 = round(x0 * ref.width / cand.width)
            ry0 = round(y0 * ref.height / cand.height)
            rx1 = max(rx0 + 1, min(round(x1 * ref.width / cand.width), ref.width))
            ry1 = max(ry0 + 1, min(round(y1 * ref.height / cand.height), ref.height))
            crop_r = ref.crop((rx0, ry0, rx1, ry1))
            zoom_r = crop_r.resize((tw, th), Image.Resampling.NEAREST)
        rows_imgs.append((f"{name} ({x0},{y0} {x1 - x0}x{y1 - y0} @ {zoom}x)", zoom_c, zoom_r))

    cols = 2 if ref is not None else 1
    max_tile_w = max(r[1].width for r in rows_imgs)
    total_w = pad + cols * (max_tile_w + pad)
    total_h = pad + sum(r[1].height + label_h + pad for r in rows_imgs)

    canvas = Image.new("RGB", (total_w, total_h), "#f4f5f7")
    draw = ImageDraw.Draw(canvas)
    y_cur = pad
    for title, zc, zr in rows_imgs:
        if zr is not None:
            draw.text((pad, y_cur), f"Ref — {title}", fill="#111111", font=font)
            draw.text((pad + max_tile_w + pad, y_cur), f"Candidate — {title}", fill="#b71c1c", font=font)
            canvas.paste(zr, (pad, y_cur + label_h))
            canvas.paste(zc, (pad + max_tile_w + pad, y_cur + label_h))
        else:
            draw.text((pad, y_cur), f"Candidate — {title}", fill="#b71c1c", font=font)
            canvas.paste(zc, (pad, y_cur + label_h))
        y_cur += label_h + zc.height + pad

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    return {
        "output": str(out_path),
        "size": f"{canvas.width}x{canvas.height}",
        "zoom": zoom,
        "rois": len(rows_imgs),
        "has_ref": ref is not None,
    }


def _resolve_safe_zone_spec(platform: str, width: int, height: int) -> tuple[str, str, dict]:
    matrix = load_visual_matrix()
    platforms = matrix["platforms"]
    pid, pdata = find_matrix_entry(platforms, platform)
    if pid is None or pdata is None:
        raise ValueError(
            f"不支持的平台：{platform}（可选：{', '.join(platforms.keys())} 及其 aliases）"
        )
    spec_map = pdata.get("safe_zone_spec") or {}
    aspect = height / float(max(1, width))
    vert = spec_map.get("vertical")
    if vert and aspect >= float(vert.get("min_aspect_h_over_w", 1.35)):
        return pid, "vertical", vert
    return pid, "default", spec_map.get("default", {"margin": 0.06, "occlusions": []})


def build_safe_zone_overlay(image_path: Path, platform: str, out_path: Path) -> dict:
    if out_path.exists():
        raise FileExistsError(f"输出文件已存在，请换路径：{out_path}")

    with Image.open(image_path) as raw:
        base = ImageOps.exif_transpose(raw).convert("RGBA")
    w, h = base.size
    platform_id, variant, spec = _resolve_safe_zone_spec(platform, w, h)

    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = load_font(max(16, w // 55))

    m = float(spec.get("margin", 0.06))
    mx, my = round(w * m), round(h * m)
    stroke = max(2, w // 400)
    draw.rectangle((mx, my, w - mx, h - my), outline=(0, 200, 120, 220), width=stroke)
    draw.text(
        (mx + 8, my + 8),
        f"SAFE MARGIN ({m:.0%}) - {platform_id.upper()} [{variant}]",
        fill=(0, 180, 100, 240),
        font=font,
    )

    zones_out = []
    for occ in spec.get("occlusions", []):
        label = occ["label"]
        rx0, ry0, rx1, ry1 = occ["box"]
        box = (round(w * rx0), round(h * ry0), round(w * rx1), round(h * ry1))
        draw.rectangle(box, fill=(230, 50, 50, 72), outline=(230, 50, 50, 220), width=stroke)
        draw.text((box[0] + 8, box[1] + 8), label, fill=(255, 255, 255, 240), font=font)
        zones_out.append({"label": label, "box_px": list(box)})

    composed = Image.alpha_composite(base, overlay).convert("RGB")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    composed.save(out_path)
    return {
        "output": str(out_path),
        "platform": platform,
        "platform_id": platform_id,
        "variant": variant,
        "size": f"{w}x{h}",
        "safe_margin": m,
        "occlusions": zones_out,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="400% 微距切片对比与平台安全区遮挡可视化")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_macro = sub.add_parser("macro", help="生成 400% 微距放大对比板")
    p_macro.add_argument("candidate", type=Path, help="待审成品图")
    p_macro.add_argument("--ref", type=Path, help="实拍参考图（可选，生成左右对照）")
    p_macro.add_argument("--roi", nargs="*", help="指定微距裁切框 x,y,w,h（可多个，留空用默认 4 处）")
    p_macro.add_argument("--zoom", type=int, default=4, help="放大倍数（2–8），默认 4")
    p_macro.add_argument("--out", type=Path, required=True, help="输出微距板路径")

    p_sz = sub.add_parser("safe-zone", help="叠加电商平台安全区与遮挡角标参考线")
    p_sz.add_argument("image", type=Path, help="待检查成图")
    p_sz.add_argument(
        "--platform",
        required=True,
        help="平台 ID 或别名（如 taobao / taobao_tmall / pdd / jd / 1688 / amazon / tiktok / tiktok_shop / douyin / shopify / xhs）",
    )
    p_sz.add_argument("--out", type=Path, required=True, help="输出预览图路径")

    args = parser.parse_args(argv)
    try:
        if args.cmd == "macro":
            parsed_rois = [parse_roi(r) for r in args.roi] if args.roi else None
            res = build_macro_plate(args.candidate, args.out, args.ref, parsed_rois, args.zoom)
        else:
            res = build_safe_zone_overlay(args.image, args.platform, args.out)
    except (OSError, ValueError) as exc:
        print(json.dumps({"pass": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1

    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
