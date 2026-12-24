"""素材总览图：把一个或多个目录里的图片拼成带编号的网格，方便做素材分配表。

用法：& $py contact_sheet.py <输出.png> <目录或图片> [<目录或图片> ...]
输出同名 .csv：编号、文件名、尺寸、清晰度（拉普拉斯方差，越大越清楚），角度/可见部件列留空由代理看图后填。
"""
import csv
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

EXTS = {".png", ".jpg", ".jpeg", ".webp"}
CELL = 360
LABEL_H = 44
COLS = 4


def collect(args):
    files = []
    for a in args:
        p = Path(a)
        if p.is_dir():
            files += sorted(f for f in p.iterdir() if f.suffix.lower() in EXTS and ".bak" not in f.name)
        elif p.is_file():
            files.append(p)
    return files


def sharpness(im):
    g = im.convert("L")
    g.thumbnail((800, 800))
    lap = np.asarray(g.filter(ImageFilter.FIND_EDGES), dtype=np.float32)
    return float(lap.var())


def font(size):
    for name in ("msyh.ttc", "simhei.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    out = Path(sys.argv[1])
    files = collect(sys.argv[2:])
    if not files:
        sys.exit("没有找到图片")
    rows = (len(files) + COLS - 1) // COLS
    sheet = Image.new("RGB", (COLS * CELL, rows * (CELL + LABEL_H)), "white")
    draw = ImageDraw.Draw(sheet)
    f = font(18)
    records = []
    for i, path in enumerate(files):
        im = Image.open(path)
        im.load()
        w, h = im.size
        sharp = sharpness(im)
        thumb = im.convert("RGB")
        thumb.thumbnail((CELL - 8, CELL - 8))
        x, y = (i % COLS) * CELL, (i // COLS) * (CELL + LABEL_H)
        sheet.paste(thumb, (x + (CELL - thumb.width) // 2, y + (CELL - thumb.height) // 2))
        name = path.name if len(path.name) <= 22 else path.name[:21] + "…"
        draw.text((x + 6, y + CELL + 2), f"#{i + 1:02d} {name}", fill="black", font=f)
        draw.text((x + 6, y + CELL + 22), f"{w}x{h}  清晰度 {sharp:.0f}", fill="#666", font=f)
        records.append({"编号": f"#{i + 1:02d}", "文件": str(path), "尺寸": f"{w}x{h}",
                        "清晰度": round(sharp), "角度": "", "可见部件": "", "适合哪屏": ""})
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    with open(out.with_suffix(".csv"), "w", newline="", encoding="utf-8-sig") as fp:
        wr = csv.DictWriter(fp, fieldnames=list(records[0]))
        wr.writeheader()
        wr.writerows(records)
    print(f"{out} ({sheet.width}x{sheet.height}), {len(files)} 张; 清单 {out.with_suffix('.csv')}")


if __name__ == "__main__":
    main()
