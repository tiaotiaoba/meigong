"""Build unlabeled, equal-width mobile thumbnail comparison boards (1:1, 3:4, or any consistent aspect ratio). No source file is modified."""
from __future__ import annotations

import argparse
import json
import random
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageOps

try:
    from ._common import composite_to_rgb, sha256_file
except ImportError:
    import sys
    _dir = str(Path(__file__).resolve().parent)
    if _dir not in sys.path:
        sys.path.insert(0, _dir)
    from _common import composite_to_rgb, sha256_file


def compare(
    rows: list[list[str]],
    output: Path,
    widths: list[int],
    seed: int,
    square_only: bool = False,
) -> dict:
    n = len(rows[0])
    if n < 2 or any(len(row) != n for row in rows):
        raise ValueError("Each row needs the same number of images (at least two).")
    if any(size < 32 or size > 1024 for size in widths):
        raise ValueError("Use thumbnail widths from 32 to 1024 px.")
    if len(set(widths)) != len(widths):
        raise ValueError("Use distinct thumbnail widths.")
    if output.exists():
        raise FileExistsError(f"Use a new review directory: {output}")

    rng = random.Random(seed)
    order = list(range(n))
    rng.shuffle(order)
    key = []
    row_ratios: list[float] = []

    for i, row in enumerate(rows):
        if i and i % n == 0:
            rng.shuffle(order)
        start = i % n
        cells = []
        expected_ratio: float | None = None
        for j in order[start:] + order[:start]:
            p = Path(row[j]).resolve(strict=True)
            with Image.open(p) as original:
                im = ImageOps.exif_transpose(original)
                w, h = im.size
            if square_only and w != h:
                raise ValueError(f"Square images only. Check {p.name}")
            ratio = h / w
            if expected_ratio is None:
                expected_ratio = ratio
            elif abs(ratio - expected_ratio) > 0.02:
                raise ValueError(
                    f"Row {i + 1} mixes different aspect ratios: {p.name} ({w}x{h})"
                )
            cells.append(
                {
                    "input": j + 1,
                    "file": p.name,
                    "size": f"{w}x{h}",
                    "sha256": sha256_file(p),
                }
            )
        if len({cell["sha256"] for cell in cells}) != n:
            raise ValueError(f"Duplicate file content in row {i + 1}")
        key.append(cells)
        row_ratios.append(expected_ratio or 1.0)

    gap = 6
    output.parent.mkdir(parents=True, exist_ok=True)
    boards: list[str] = []
    with TemporaryDirectory(dir=output.parent) as td:
        for size in widths:
            row_heights = [max(1, round(size * r)) for r in row_ratios]
            total_h = sum(row_heights) + (len(rows) - 1) * gap
            total_w = n * size + (n - 1) * gap
            sheet = Image.new("RGB", (total_w, total_h), "#e2e4e5")
            y_cursor = 0
            for y, cells in enumerate(key):
                cell_h = row_heights[y]
                for x, cell in enumerate(cells):
                    with Image.open(rows[y][cell["input"] - 1]) as original:
                        im = composite_to_rgb(ImageOps.exif_transpose(original), bg_color="#FFFFFF")
                        im = im.resize((size, cell_h), Image.Resampling.LANCZOS)
                        at = (x * (size + gap), y_cursor)
                        sheet.paste(im, at)
                y_cursor += cell_h + gap
            board_name = f"blind-{size}.png"
            sheet.save(Path(td) / board_name)
            boards.append(str(output / board_name))
        (Path(td) / "key.json").write_text(
            json.dumps({"seed": seed, "rows": key}, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        output.mkdir()
        for f in Path(td).iterdir():
            f.rename(output / f.name)
    return {"output": str(output), "seed": seed, "boards": boards, "rows": len(rows)}


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--row",
        nargs="+",
        action="append",
        required=True,
        help="One product per row (supports 1:1, 3:4, or any consistent aspect ratio per row).",
    )
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--sizes", type=int, nargs="+", default=[160, 240])
    cli.add_argument("--seed", type=int)
    cli.add_argument(
        "--square-only",
        action="store_true",
        help="Reject non-square images (legacy strict 1:1 mode).",
    )
    args = cli.parse_args(argv)
    try:
        res = compare(
            args.row,
            args.out,
            args.sizes,
            args.seed if args.seed is not None else secrets.randbits(32),
            square_only=args.square_only,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
    except (OSError, ValueError) as exc:
        cli.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
