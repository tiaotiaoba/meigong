"""多平台一键防拉伸高清规范导出与交付清单生成器（Multi-Platform Delivery Exporter）。

从 2K 母图安全派生各平台上传规格（透明通道自动合成到 --pad-color），绝不覆盖原件，
自动检测同名冲突、解码核尺寸、计算 SHA-256 哈希并生成 delivery_manifest.json。

支持预设（11 种单格式预设，可经 --presets 多选）：
- taobao_main_1_1   : 1440x1440 JPG(q=94)
- taobao_main_3_4   : 1440x1920 JPG(q=94)
- taobao_detail_pc  : 宽度 1500px 等比高清 JPG（取消旧 750px PC 版）
- taobao_detail_mob : 宽度 750px 等比手机版 JPG
- pdd_main          : 1440x1440 JPG(q=92)
- amazon_main       : 2000x2000 JPG(q=95)
- amazon_aplus_std  : 970x600 JPG(q=94)
- amazon_aplus_prem : 1464x600 JPG(q=94)
- tiktok_vertical   : 1080x1920 JPG(q=94)
- shopify_square    : 2048x2048 WEBP(q=90)
- master_white_2k   : 2048x2048 无损 PNG

用法：
  python export_pack.py master.png --out delivery/pack --presets taobao_main_1_1 taobao_detail_pc amazon_main
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from PIL import Image, ImageOps

try:
    from ._common import collect_images, composite_to_rgb, sha256_file
except ImportError:
    _dir = str(Path(__file__).resolve().parent)
    if _dir not in sys.path:
        sys.path.insert(0, _dir)
    from _common import collect_images, composite_to_rgb, sha256_file

PRESETS: dict[str, dict] = {
    "taobao_main_1_1": {"mode": "fit_exact", "size": (1440, 1440), "ext": ".jpg", "quality": 94, "note": "淘宝/天猫 1:1 主图"},
    "taobao_main_3_4": {"mode": "fit_exact", "size": (1440, 1920), "ext": ".jpg", "quality": 94, "note": "淘宝/天猫 3:4 竖版主图"},
    "taobao_detail_pc": {"mode": "fit_width", "width": 1500, "ext": ".jpg", "quality": 94, "note": "淘宝 PC 端 1500px 高清详情"},
    "taobao_detail_mob": {"mode": "fit_width", "width": 750, "ext": ".jpg", "quality": 92, "note": "淘宝手机端 750px 详情"},
    "pdd_main": {"mode": "fit_exact", "size": (1440, 1440), "ext": ".jpg", "quality": 92, "note": "拼多多 1:1 主图"},
    "amazon_main": {"mode": "fit_exact", "size": (2000, 2000), "ext": ".jpg", "quality": 95, "note": "Amazon 2000x2000 主图"},
    "amazon_aplus_std": {"mode": "fit_exact", "size": (970, 600), "ext": ".jpg", "quality": 94, "note": "Amazon Standard A+"},
    "amazon_aplus_prem": {"mode": "fit_exact", "size": (1464, 600), "ext": ".jpg", "quality": 94, "note": "Amazon Premium A+"},
    "tiktok_vertical": {"mode": "fit_exact", "size": (1080, 1920), "ext": ".jpg", "quality": 94, "note": "TikTok/抖音 9:16 竖图"},
    "shopify_square": {"mode": "fit_exact", "size": (2048, 2048), "ext": ".webp", "quality": 90, "note": "Shopify 独立站 2K WebP"},
    "master_white_2k": {"mode": "fit_exact", "size": (2048, 2048), "ext": ".png", "quality": None, "note": "2K 棚拍无损 PNG 母图"},
}


def _resize_image(im: Image.Image, spec: dict, pad_color: str = "#FFFFFF") -> tuple[Image.Image, bool]:
    """Resize without distorting product aspect ratio. Returns (image, was_upscaled)."""
    w, h = im.size
    if spec["mode"] == "fit_width":
        target_w = spec["width"]
        target_h = max(1, round(h * target_w / w))
        upscaled = target_w > w
        return im.resize((target_w, target_h), Image.Resampling.LANCZOS), upscaled

    tw, th = spec["size"]
    ratio_src = w / h
    ratio_dst = tw / th
    upscaled = tw > w or th > h
    if abs(ratio_src - ratio_dst) <= 0.015:
        return im.resize((tw, th), Image.Resampling.LANCZOS), upscaled

    # Aspect ratio differs: letterbox/contain instead of stretching product geometry
    fitted = ImageOps.contain(im, (tw, th), method=Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (tw, th), pad_color)
    canvas.paste(fitted, ((tw - fitted.width) // 2, (th - fitted.height) // 2))
    return canvas, upscaled


def export_assets(
    inputs: list[Path],
    out_dir: Path,
    presets: list[str],
    pad_color: str = "#FFFFFF",
) -> dict:
    if out_dir.exists() and any(out_dir.iterdir()):
        raise FileExistsError(f"输出目录非空，为防止覆盖旧交付请使用新目录：{out_dir}")
    for p in presets:
        if p not in PRESETS:
            raise ValueError(f"未知导出预设：{p}（可选：{', '.join(PRESETS)}）")

    files = collect_images(inputs, strict_missing=True)
    if not files:
        raise ValueError("没有可导出的图片")

    out_dir.mkdir(parents=True, exist_ok=True)
    records = []
    used_paths: set[Path] = set()
    for src in files:
        src_sha = sha256_file(src)
        with Image.open(src) as raw:
            im = composite_to_rgb(ImageOps.exif_transpose(raw), bg_color=pad_color)
            orig_size = f"{im.width}x{im.height}"
            for preset_name in presets:
                spec = PRESETS[preset_name]
                preset_dir = out_dir / preset_name
                preset_dir.mkdir(parents=True, exist_ok=True)
                dst = preset_dir / f"{src.stem}_{preset_name}{spec['ext']}"
                if dst in used_paths or dst.exists():
                    ext_tag = src.suffix.lstrip(".").lower() or "img"
                    dst = preset_dir / f"{src.stem}_{ext_tag}_{preset_name}{spec['ext']}"
                if dst in used_paths or dst.exists():
                    raise FileExistsError(f"检测到输出文件名冲突，请先重命名同名输入文件：{src}")
                used_paths.add(dst)

                out_img, upscaled = _resize_image(im, spec, pad_color=pad_color)
                save_kwargs = {}
                if spec["ext"] in (".jpg", ".webp") and spec["quality"]:
                    save_kwargs["quality"] = spec["quality"]
                if spec["ext"] == ".jpg":
                    save_kwargs["subsampling"] = 0
                out_img.save(dst, **save_kwargs)
                # Decode-verify output dimensions
                with Image.open(dst) as verify_im:
                    actual_size = f"{verify_im.width}x{verify_im.height}"
                records.append(
                    {
                        "source": str(src),
                        "source_size": orig_size,
                        "source_sha256": src_sha,
                        "preset": preset_name,
                        "preset_note": spec["note"],
                        "output": str(dst),
                        "output_size": actual_size,
                        "output_sha256": sha256_file(dst),
                        "upscaled_warning": upscaled,
                    }
                )

    manifest = {
        "schema_version": "6.1.0",
        "exported_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "output_dir": str(out_dir.resolve()),
        "presets": presets,
        "count": len(records),
        "upscaled_count": sum(1 for r in records if r["upscaled_warning"]),
        "note": "所有导出均保持实物几何不拉伸且透明底合成至 pad_color；JPG/WebP 预设为有损高质量编码，请保留无损母图原件。",
        "files": records,
    }
    manifest_path = out_dir / "delivery_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="多平台防拉伸高清规范导出与哈希交付清单生成工具")
    parser.add_argument("inputs", nargs="+", type=Path, help="母图文件或目录（只读不改）")
    parser.add_argument("--out", type=Path, required=True, help="新交付输出目录")
    parser.add_argument(
        "--presets",
        nargs="+",
        required=True,
        choices=tuple(PRESETS.keys()),
        help="目标平台规格预设（可多选）",
    )
    parser.add_argument("--pad-color", default="#FFFFFF", help="画幅不一致或透明通道合成填充色，默认 #FFFFFF")
    args = parser.parse_args(argv)
    try:
        res = export_assets(args.inputs, args.out, args.presets, pad_color=args.pad_color)
    except (OSError, ValueError) as exc:
        print(json.dumps({"pass": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
