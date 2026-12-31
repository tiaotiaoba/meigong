"""套图防重检查：对一组图片两两算结构（dHash）和颜色直方图相似度，报出疑似重复的对。

用法：
  python set_dedup.py <目录或图片> [<目录或图片> ...] [--threshold 0.85] [--crop-center 0.6] [--json]
"""
from __future__ import annotations

import argparse
import json
import sys
from itertools import combinations
from pathlib import Path

from PIL import Image, ImageOps

EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


class HistVector(list):
    """Lightweight 512-bin normalized histogram compatible with numpy-style .argmax() / .sum()."""

    def argmax(self) -> int:
        return max(range(len(self)), key=self.__getitem__)

    def sum(self) -> float:
        return float(sum(self))


def _crop_center(im: Image.Image, ratio: float) -> Image.Image:
    if ratio >= 1.0:
        return im
    w, h = im.size
    cw, ch = max(1, int(round(w * ratio))), max(1, int(round(h * ratio)))
    x0, y0 = (w - cw) // 2, (h - ch) // 2
    return im.crop((x0, y0, x0 + cw, y0 + ch))


def _pixels(im: Image.Image):
    fn = getattr(im, "get_flattened_data", None)
    return fn() if callable(fn) else im.getdata()


def dhash(im: Image.Image, size: int = 8) -> list[bool]:
    g = im.convert("L").resize((size + 1, size), Image.Resampling.LANCZOS)
    px = list(_pixels(g))
    bits: list[bool] = []
    stride = size + 1
    for y in range(size):
        row_start = y * stride
        for x in range(size):
            bits.append(px[row_start + x + 1] > px[row_start + x])
    return bits


def hist(im: Image.Image) -> HistVector:
    small = im.convert("RGB").resize((128, 128), Image.Resampling.BILINEAR)
    bins = [0] * 512
    for r, g, b in _pixels(small):
        bins[(r // 32) * 64 + (g // 32) * 8 + (b // 32)] += 1
    total = float(sum(bins)) or 1.0
    return HistVector(c / total for c in bins)


def analyze_pairs(
    files: list[Path], threshold: float = 0.85, crop_center: float = 1.0
) -> dict:
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("threshold must be in [0, 1]")
    if not 0.1 <= crop_center <= 1.0:
        raise ValueError("crop-center must be in [0.1, 1.0]")

    feats: dict[Path, tuple[list[bool], HistVector]] = {}
    for f in files:
        with Image.open(f) as im:
            im = ImageOps.exif_transpose(im)
            if crop_center < 1.0:
                im = _crop_center(im, crop_center)
            feats[f] = (dhash(im), hist(im))

    pairs = []
    for a, b in combinations(files, 2):
        ha, ca = feats[a]
        hb, cb = feats[b]
        s_struct = sum(x == y for x, y in zip(ha, hb)) / len(ha)
        s_color = sum(min(x, y) for x, y in zip(ca, cb))
        score = 0.6 * s_struct + 0.4 * s_color
        pairs.append(
            {
                "score": round(score, 4),
                "struct": round(s_struct, 4),
                "color": round(s_color, 4),
                "flagged": score >= threshold,
                "a": a.name,
                "b": b.name,
                "a_path": str(a),
                "b_path": str(b),
            }
        )
    pairs.sort(reverse=True, key=lambda p: p["score"])
    flagged = [p for p in pairs if p["flagged"]]
    return {
        "files": len(files),
        "pairs_total": len(pairs),
        "threshold": threshold,
        "crop_center": crop_center,
        "flagged_count": len(flagged),
        "pairs": pairs,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="套图结构与颜色查重（零 NumPy 依赖）")
    parser.add_argument("inputs", nargs="+", help="图片文件或目录")
    parser.add_argument("--threshold", type=float, default=0.85, help="疑似重复阈值 [0,1]，默认 0.85")
    parser.add_argument(
        "--crop-center",
        type=float,
        default=1.0,
        help="只比对中心区域占比（如 0.6 用于同模板 SKU 卡排除框外版式干扰）",
    )
    parser.add_argument("--json", action="store_true", help="输出结构化 JSON")
    args = parser.parse_args(argv)

    files: list[Path] = []
    for raw in args.inputs:
        p = Path(raw)
        if p.is_dir():
            files += sorted(
                f for f in p.iterdir() if f.suffix.lower() in EXTS and ".bak" not in f.name
            )
        elif p.is_file():
            files.append(p)
    files = list(dict.fromkeys(f.resolve() for f in files if f.is_file()))
    if len(files) < 2:
        parser.error("至少需要 2 张图片进行比对")

    try:
        res = analyze_pairs(files, threshold=args.threshold, crop_center=args.crop_center)
    except ValueError as exc:
        parser.error(str(exc))

    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    print(
        f"{res['files']} 张，{res['pairs_total']} 对，阈值 {res['threshold']}，"
        f"疑似重复 {res['flagged_count']} 对"
    )
    limit = max(res["flagged_count"], 5)
    for p in res["pairs"][:limit]:
        tag = "疑似重复" if p["flagged"] else "        "
        print(
            f"{tag} {p['score']:.2f} (结构 {p['struct']:.2f} 颜色 {p['color']:.2f})  "
            f"{p['a']}  <->  {p['b']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
