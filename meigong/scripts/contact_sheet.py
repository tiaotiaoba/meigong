"""素材总览图与质量初筛：把一个或多个目录里的图片拼成带编号的网格，输出 CSV / JSON 素材分配表。

用法：
  python contact_sheet.py <输出.png> <目录或图片> [<目录或图片> ...] [--cols 4] [--min-px 1000] [--json]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageStat

EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
CELL = 360
LABEL_H = 56


def collect(inputs: list[str]) -> list[Path]:
    files: list[Path] = []
    for raw in inputs:
        p = Path(raw)
        if p.is_dir():
            files += sorted(
                f for f in p.iterdir() if f.suffix.lower() in EXTS and ".bak" not in f.name
            )
        elif p.is_file():
            files.append(p)
    return list(dict.fromkeys(f.resolve() for f in files if f.is_file()))


def sharpness(im: Image.Image) -> float:
    g = im.convert("L")
    g.thumbnail((800, 800))
    edges = g.filter(ImageFilter.FIND_EDGES)
    return float(ImageStat.Stat(edges).var[0])


def mean_luma(im: Image.Image) -> float:
    g = im.convert("L")
    g.thumbnail((400, 400))
    return float(ImageStat.Stat(g).mean[0])


def load_font(size: int) -> ImageFont.ImageFont:
    candidates = (
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "NotoSansCJK-Regular.ttc",
        "PingFang.ttc",
        "msyh.ttc",
        "simhei.ttf",
        "DejaVuSans.ttf",
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def build_contact_sheet(
    out: Path,
    files: list[Path],
    cols: int = 4,
    min_px: int = 1000,
    blur_threshold: float = 120.0,
) -> dict:
    if not files:
        raise ValueError("没有找到图片")
    cols = max(1, cols)
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * CELL, rows * (CELL + LABEL_H)), "white")
    draw = ImageDraw.Draw(sheet)
    f = load_font(16)
    records = []

    for i, path in enumerate(files):
        with Image.open(path) as raw_im:
            im = ImageOps.exif_transpose(raw_im)
            w, h = im.size
            sharp = sharpness(im)
            luma = mean_luma(im)
            thumb = im.convert("RGB")
            thumb.thumbnail((CELL - 12, CELL - 12), Image.Resampling.LANCZOS)

        flags: list[str] = []
        if min(w, h) < min_px:
            flags.append("LOW_RES")
        if sharp < blur_threshold:
            flags.append("BLURRY")
        if luma < 45:
            flags.append("DARK")

        x, y = (i % cols) * CELL, (i // cols) * (CELL + LABEL_H)
        sheet.paste(thumb, (x + (CELL - thumb.width) // 2, y + (CELL - thumb.height) // 2))
        name = path.name if len(path.name) <= 22 else path.name[:21] + "…"
        draw.text((x + 8, y + CELL + 2), f"#{i + 1:02d} {name}", fill="black", font=f)
        flag_str = " ".join(flags) if flags else "OK"
        color = "#c62828" if flags else "#2e7d32"
        draw.text(
            (x + 8, y + CELL + 24),
            f"{w}x{h} 清晰度 {sharp:.0f} [{flag_str}]",
            fill=color,
            font=f,
        )
        records.append(
            {
                "编号": f"#{i + 1:02d}",
                "文件": str(path),
                "尺寸": f"{w}x{h}",
                "清晰度": round(sharp),
                "亮度均值": round(luma, 1),
                "质量标记": ",".join(flags) if flags else "OK",
                "角度": "",
                "可见部件": "",
                "适合哪屏": "",
            }
        )

    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    csv_path = out.with_suffix(".csv")
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as fp:
        wr = csv.DictWriter(fp, fieldnames=list(records[0]))
        wr.writeheader()
        wr.writerows(records)
    return {
        "sheet": str(out),
        "csv": str(csv_path),
        "size": f"{sheet.width}x{sheet.height}",
        "count": len(files),
        "flagged": sum(1 for r in records if r["质量标记"] != "OK"),
        "records": records,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成带清晰度与分辨率体检标记的素材总览图")
    parser.add_argument("output", type=Path, help="输出总览图路径（如 work/contact.png）")
    parser.add_argument("inputs", nargs="+", help="图片文件或目录")
    parser.add_argument("--cols", type=int, default=4, help="每行列数，默认 4")
    parser.add_argument("--min-px", type=int, default=1000, help="最低短边像素告警阈值，默认 1000")
    parser.add_argument("--blur-threshold", type=float, default=120.0, help="清晰度告警阈值，默认 120")
    parser.add_argument("--json", action="store_true", help="输出结构化 JSON 并写同名 .json")
    args = parser.parse_args(argv)

    files = collect(args.inputs)
    if not files:
        parser.error("没有找到图片")

    res = build_contact_sheet(
        args.output,
        files,
        cols=args.cols,
        min_px=args.min_px,
        blur_threshold=args.blur_threshold,
    )
    if args.json:
        json_path = args.output.with_suffix(".json")
        json_path.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(
            f"{res['sheet']} ({res['size']}), {res['count']} 张（异常标记 {res['flagged']} 张）; "
            f"清单 {res['csv']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
