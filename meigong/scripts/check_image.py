"""电商与工业品图交付前机械检查与并排对比图生成。

用法：
  python check_image.py <待审图片> [--size 1200x1200] [--min-size 1200x1200] [--transparent]
                        [--like <同尺寸底图>] [--ref <实拍参考图>] [--side-by-side <输出对比图.png>]
"""

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps


def load_font(size=20):
    for candidate in ("NotoSansCJK-Regular.ttc", "msyh.ttc", "simhei.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def parse_wh(spec):
    w_s, h_s = spec.lower().split("x")
    return int(w_s), int(h_s)


def make_side_by_side(ref_path: Path, out_path: Path, dst_path: Path, height: int = 900) -> str:
    ims = []
    for p in (ref_path, out_path):
        with Image.open(p) as src:
            rgb = ImageOps.exif_transpose(src).convert("RGB")
            new_w = max(1, round(rgb.width * height / rgb.height))
            ims.append((p.name, f"{rgb.width}x{rgb.height}", rgb.resize((new_w, height), Image.LANCZOS)))
    canvas_w = sum(item[2].width for item in ims) + 30
    canvas = Image.new("RGB", (canvas_w, height + 48), "white")
    draw = ImageDraw.Draw(canvas)
    font = load_font(20)
    x = 10
    for tag, (name, orig_sz, im) in zip(("实拍/参考", "待审成品"), ims):
        canvas.paste(im, (x, 42))
        label = ("Reference" if x == 10 else "Candidate") + f" ({orig_sz})"
        draw.text((x, 10), label, fill="black", font=font)
        x += im.width + 10
    if dst_path.exists():
        raise FileExistsError("对照图已存在，请另选输出路径")
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(dst_path)
    return str(dst_path)


def main():
    parser = argparse.ArgumentParser(description="电商图交付前机械检查与并排对比图生成")
    parser.add_argument("image", help="待检查成品图片路径")
    parser.add_argument("--size", help="精确目标尺寸，如 1024x1024")
    parser.add_argument("--min-size", help="最小尺寸下限，如 1200x1200（用于淘宝 1:1 主图等）")
    parser.add_argument("--transparent", action="store_true", help="要求真实透明背景（PNG/WebP alpha）")
    parser.add_argument("--like", help="局部编辑对照底图（要求同尺寸并统计像素改动占比）")
    parser.add_argument("--ref", help="实拍参考图（用于生成左实拍右成品并排对比图，允许不同尺寸）")
    parser.add_argument("--side-by-side", help="输出并排对比图路径，如 work/compare.png")
    parser.add_argument(
        "--lock-mask", help="配合 --like 核验允许修改的区域。灰度遮罩白色允许，黑色保护，拒绝中间值"
    )
    args = parser.parse_args()

    path = Path(args.image)
    if not path.is_file():
        print(
            json.dumps({"image": str(path), "pass": False, "errors": ["文件不存在"]}, ensure_ascii=False)
        )
        return 1

    errors = []
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source)
        report = {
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
                    from functools import reduce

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
                            hist = mask.histogram()
                            if sum(hist[1:255]) or not hist[0]:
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


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        print(json.dumps({"pass": False, "errors": [str(exc)]}, ensure_ascii=False))
        sys.exit(1)
