"""整套成品查重：算每张图的感知哈希（dHash + 颜色直方图），列出相似度过高的图对。

用法：python set_dedup.py <成品目录或图片...> [--threshold 0.85]
相似度 = 0.6*结构相似(dHash) + 0.4*颜色相似(直方图交集)，>= 阈值的图对标为「疑似重复」。
只是提示，最终由代理看图判断：同机位同构图、只换字换背景的要重做。
"""

import sys
from itertools import combinations
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def dhash(im, size=16):
    g = np.asarray(im.convert("L").resize((size + 1, size), Image.LANCZOS), dtype=np.int16)
    return (g[:, 1:] > g[:, :-1]).flatten()


def hist(im):
    a = np.asarray(im.convert("RGB").resize((128, 128)), dtype=np.int32) // 32
    idx = a[..., 0] * 64 + a[..., 1] * 8 + a[..., 2]
    h = np.bincount(idx.ravel(), minlength=512).astype(np.float64)
    return h / h.sum()


def main():
    args = sys.argv[1:]
    thr = 0.85
    if "--threshold" in args:
        i = args.index("--threshold")
        thr = float(args[i + 1])
        del args[i : i + 2]
    files = []
    for a in args:
        p = Path(a)
        if p.is_dir():
            files += sorted(f for f in p.iterdir() if f.suffix.lower() in EXTS and ".bak" not in f.name)
        elif p.is_file():
            files.append(p)
    if not 0 <= thr <= 1:
        sys.exit("threshold must be in [0, 1]")
    files = list(dict.fromkeys(f.resolve() for f in files if f.is_file()))
    if len(files) < 2:
        sys.exit(__doc__)
    feats = {}
    for f in files:
        with Image.open(f) as im:
            im = ImageOps.exif_transpose(im)
            feats[f] = (dhash(im), hist(im))
    pairs = []
    for a, b in combinations(files, 2):
        s_struct = 1 - np.count_nonzero(feats[a][0] != feats[b][0]) / feats[a][0].size
        s_color = np.minimum(feats[a][1], feats[b][1]).sum()
        pairs.append((0.6 * s_struct + 0.4 * s_color, s_struct, s_color, a, b))
    pairs.sort(reverse=True, key=lambda p: p[0])
    flagged = [p for p in pairs if p[0] >= thr]
    print(f"{len(files)} 张，{len(pairs)} 对，阈值 {thr}，疑似重复 {len(flagged)} 对")
    for s, ss, sc, a, b in pairs[: max(len(flagged), 5)]:
        tag = "疑似重复" if s >= thr else "        "
        print(f"{tag} {s:.2f} (结构 {ss:.2f} 颜色 {sc:.2f})  {a.name}  <->  {b.name}")


if __name__ == "__main__":
    main()
