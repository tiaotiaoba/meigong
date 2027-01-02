"""Shared deterministic helpers and constants for Meigong V6.1.0 static image scripts."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Iterable

from PIL import Image, ImageEnhance, ImageFont

UV_BRIGHTNESS = 1.55
UV_CONTRAST = 1.35
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}

_FONT_CANDIDATES = (
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "NotoSansCJK-Regular.ttc",
    "PingFang.ttc",
    "msyh.ttc",
    "simhei.ttf",
    "DejaVuSans.ttf",
)


def setup_utf8_io() -> None:
    """Safely reconfigure stdout/stderr to UTF-8 on platforms with legacy encodings."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest using chunked 1 MiB reads."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as fp:
        for chunk in iter(lambda: fp.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_json(path: Path, data: Any) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def resolve_path(base: Path, raw: str) -> Path:
    p = Path(raw).expanduser()
    return p if p.is_absolute() else base / p


def collect_images(
    inputs: Iterable[str | Path],
    *,
    strict_missing: bool = False,
) -> list[Path]:
    """Collect deduplicated image paths from files/directories, excluding *.bak* backups."""
    files: list[Path] = []
    for raw in inputs:
        p = Path(raw).expanduser()
        if p.is_dir():
            files.extend(
                sorted(
                    f
                    for f in p.iterdir()
                    if f.is_file()
                    and f.suffix.lower() in IMAGE_EXTS
                    and ".bak" not in f.name.lower()
                )
            )
        elif p.is_file():
            if strict_missing and p.suffix.lower() not in IMAGE_EXTS:
                raise ValueError(f"不是支持的图片格式：{p}")
            if p.suffix.lower() in IMAGE_EXTS and ".bak" not in p.name.lower():
                files.append(p)
        elif strict_missing:
            raise FileNotFoundError(f"不是图片或目录：{p}")
    return list(dict.fromkeys(f.resolve() for f in files if f.is_file()))


def load_font(size: int = 18) -> ImageFont.ImageFont:
    for candidate in _FONT_CANDIDATES:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def has_non_opaque_alpha(im: Image.Image) -> tuple[bool, float]:
    """Detect whether an image contains any pixel with alpha < 255."""
    has_alpha_info = (
        "A" in im.getbands()
        or im.mode in ("RGBA", "LA", "PA", "RGBa", "La")
        or (im.mode == "P" and "transparency" in im.info)
    )
    if not has_alpha_info:
        return False, 1.0
    rgba = im.convert("RGBA")
    alpha_hist = rgba.getchannel("A").histogram()
    total = rgba.width * rgba.height
    opaque = alpha_hist[255] if len(alpha_hist) > 255 else 0
    return opaque < total, round(opaque / max(1, total), 4)


def composite_to_rgb(im: Image.Image, bg_color: str = "#FFFFFF") -> Image.Image:
    """Safely convert any image to RGB by alpha-compositing transparency onto bg_color."""
    has_trans, _ = has_non_opaque_alpha(im)
    if has_trans or "A" in im.getbands() or im.mode == "P":
        rgba = im.convert("RGBA")
        bg = Image.new("RGBA", rgba.size, bg_color)
        return Image.alpha_composite(bg, rgba).convert("RGB")
    return im.convert("RGB")


def render_uv_image(rgb: Image.Image) -> Image.Image:
    """Apply standardized UV inspection enhancement (brightness x1.55, contrast x1.35)."""
    base = rgb.convert("RGB")
    return ImageEnhance.Contrast(
        ImageEnhance.Brightness(base).enhance(UV_BRIGHTNESS)
    ).enhance(UV_CONTRAST)
