"""0.5 秒极速方案对比板：一键生成「大图 + 240px 手机搜索缩图」横排对比图（支持 1:1 与 3:4）。

用于定调探索与单张返修快审档，零表单负担，直交选版。

用法：
  python quick_board.py --out review/board.jpg "旧版=old.png" "方案A=a.png" "方案B=b.png"
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

COLORS = ("#fca5a5", "#86efac", "#93c5fd", "#fde047", "#f9a8d4", "#c4b5fd")


def load_font(size: int = 20) -> ImageFont.ImageFont:
    for candidate in (
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "NotoSansCJK-Regular.ttc",
        "PingFang.ttc",
        "msyh.ttc",
        "simhei.ttf",
        "DejaVuSans.ttf",
    ):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def parse_item(raw: str) -> tuple[str, Path]:
    if "=" in raw:
        left, right = raw.split("=", 1)
        if right.strip() and not Path(raw).is_file():
            return left.strip(), Path(right.strip())
    p = Path(raw)
    return p.stem, p


def build_board(
    items: list[tuple[str, Path]],
    out_path: Path,
    *,
    big_size: int = 460,
    mobile_size: int = 240,
    overwrite: bool = False,
) -> dict:
    if not items:
        raise ValueError("至少提供 1 组 标题=图片路径")
    if out_path.exists() and not overwrite:
        raise FileExistsError(f"对比板已存在，请换路径或显式传 --overwrite：{out_path}")

    resolved: list[tuple[str, Path]] = []
    for title, p in items:
        rp = p.expanduser().resolve()
        if not rp.is_file():
            raise FileNotFoundError(f"图片不存在：{rp}")
        resolved.append((title or rp.stem, rp))

    pad, hdr = 20, 42
    n = len(resolved)
    width = pad * (n + 1) + big_size * n
    height = pad + hdr + big_size + pad + hdr + mobile_size + pad
    canvas = Image.new("RGB", (width, height), "#141417")
    draw = ImageDraw.Draw(canvas)
    font = load_font(22)
    font_sm = load_font(18)

    for i, (title, p) in enumerate(resolved):
        x = pad + i * (big_size + pad)
        col = COLORS[i % len(COLORS)]
        draw.text((x, pad + 6), title, fill=col, font=font)
        with Image.open(p) as im:
            rgb = ImageOps.exif_transpose(im).convert("RGB")
        big = ImageOps.contain(rgb, (big_size, big_size), Image.Resampling.LANCZOS)
        bx = x + (big_size - big.width) // 2
        by = pad + hdr + (big_size - big.height) // 2
        canvas.paste(big, (bx, by))

        y_mob_lbl = pad + hdr + big_size + pad
        draw.text(
            (x + max(0, (big_size - mobile_size) // 2), y_mob_lbl + 8),
            f"240px Mobile · {title[:10]}",
            fill="#d4d4d8",
            font=font_sm,
        )
        mob = ImageOps.contain(rgb, (mobile_size, mobile_size), Image.Resampling.LANCZOS)
        bg_x = x + (big_size - mobile_size - 16) // 2
        bg_y = y_mob_lbl + hdr - 4
        draw.rectangle(
            [bg_x, bg_y, bg_x + mobile_size + 16, bg_y + mobile_size + 16],
            fill="#f5f5f5",
        )
        canvas.paste(
            mob,
            (
                bg_x + 8 + (mobile_size - mob.width) // 2,
                bg_y + 8 + (mobile_size - mob.height) // 2,
            ),
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, quality=92)
    return {"output": str(out_path), "count": n, "size": f"{width}x{height}"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="0.5 秒生成「大图 + 240px 手机搜索」多方案对比板")
    parser.add_argument("--out", type=Path, required=True, help="输出对比板路径（.jpg/.png）")
    parser.add_argument("--big-size", type=int, default=460, help="大图格边长，默认 460")
    parser.add_argument("--mobile-size", type=int, default=240, help="手机缩图边长，默认 240")
    parser.add_argument("--overwrite", action="store_true", help="允许覆盖已有输出文件")
    parser.add_argument("items", nargs="+", help="格式：'标签=图片路径' 或直接传图片路径")
    args = parser.parse_args(argv)
    try:
        res = build_board(
            [parse_item(x) for x in args.items],
            args.out,
            big_size=args.big_size,
            mobile_size=args.mobile_size,
            overwrite=args.overwrite,
        )
    except (OSError, ValueError) as exc:
        print(json.dumps({"pass": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
