"""Build unlabeled, equal-width product comparisons. No source file is modified."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import secrets
from tempfile import TemporaryDirectory

from PIL import Image, ImageOps


def compare(rows, output, widths, seed):
    n = len(rows[0])
    if n < 2 or any(len(row) != n for row in rows):
        raise ValueError("Each row needs the same number of images (at least two).")
    if any(size < 32 or size > 1024 for size in widths):
        raise ValueError("Use thumbnail widths from 32 to 1024 px.")
    if len(set(widths)) != len(widths):
        raise ValueError("Use distinct thumbnail widths.")
    if output.exists():
        raise FileExistsError(f"Use a new review directory: {output}")
    # Balance old/A/B placement across rows. Only the reviewer gets the blind boards.
    rng = random.Random(seed)
    order = list(range(n))
    rng.shuffle(order)
    key = []
    for i, row in enumerate(rows):
        if i and i % n == 0:
            rng.shuffle(order)
        start = i % n
        cells = []
        for j in order[start:] + order[:start]:
            p = Path(row[j]).resolve(strict=True)
            cells.append({"input": j + 1, "file": p.name,
                          "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
        if len({cell["sha256"] for cell in cells}) != n:
            raise ValueError(f"Duplicate file content in row {i + 1}")
        key.append(cells)
    gap = 6
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as td:
        for size in widths:
            sheet = Image.new("RGB", (n * size + (n - 1) * gap,
                              len(rows) * size + (len(rows) - 1) * gap), "#e2e4e5")
            for y, cells in enumerate(key):
                for x, cell in enumerate(cells):
                    with Image.open(rows[y][cell["input"] - 1]) as original:
                        im = ImageOps.exif_transpose(original).convert("RGBA")
                        if im.width != im.height:
                            raise ValueError(f"Square images only. Check {cell['file']}")
                        im = im.resize((size, size), Image.Resampling.LANCZOS)
                        at = (x * (size + gap), y * (size + gap))
                        sheet.paste("white", (*at, at[0] + size, at[1] + size))
                        sheet.paste(im, at, im)
            sheet.save(Path(td) / f"blind-{size}.png")
        (Path(td) / "key.json").write_text(json.dumps(
            {"seed": seed, "rows": key}, indent=2, ensure_ascii=False), encoding="utf-8")
        output.mkdir()
        for f in Path(td).iterdir():
            f.rename(output / f.name)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--row", nargs="+", action="append", required=True,
                     help="One product per row. Keep the same version order in each row.")
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--sizes", type=int, nargs="+", default=[160, 240])
    cli.add_argument("--seed", type=int)
    args = cli.parse_args()
    try:
        compare(args.row, args.out, args.sizes,
                args.seed if args.seed is not None else secrets.randbits(32))
    except (OSError, ValueError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
