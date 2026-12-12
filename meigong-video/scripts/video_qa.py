#!/usr/bin/env python3
"""Deterministic Video QA, Motion/Loudness Analyzer & Clipcheck Generator for meigong-video.

Uses stdlib + numpy + PIL + ffprobe/ffmpeg (no cv2 dependency).
Checks resolution, fps, codec/pix_fmt, audio/video duration sync, ebur128 loudness &
true peak, black frames, freeze frames, in-shot repeat/jump glitches, 30->24fps cadence
judder, builds <=1600px QA contact sheet and optional 8-panel anchor/guide clipcheck JPG.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def require_tool(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f"Required tool '{name}' not found on PATH.")
    return path


def run_cmd(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def run_cmd_bytes(cmd: list[str]) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(cmd, check=False, capture_output=True)


def parse_fps(raw: str | None) -> float:
    if not raw:
        return 0.0
    if "/" in raw:
        num, den = raw.split("/", 1)
        try:
            d = float(den)
            return round(float(num) / d, 3) if d else 0.0
        except ValueError:
            return 0.0
    try:
        return round(float(raw), 3)
    except ValueError:
        return 0.0


def parse_ratio(raw: str) -> float:
    rw, rh = [float(x) for x in raw.split(":", 1)]
    if not (math.isfinite(rw) and math.isfinite(rh)) or rw <= 0 or rh <= 0:
        raise ValueError(f"Invalid ratio: {raw}")
    return rw / rh


def probe_video(video_path: Path) -> dict[str, Any]:
    ffprobe = require_tool("ffprobe")
    proc = run_cmd(
        [
            ffprobe,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(video_path),
        ]
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def detect_black_frames(video_path: Path, min_duration: float = 0.5) -> list[dict[str, float]]:
    ffmpeg = require_tool("ffmpeg")
    proc = run_cmd(
        [
            ffmpeg,
            "-hide_banner",
            "-i",
            str(video_path),
            "-vf",
            f"blackdetect=d={min_duration}:pix_th=0.10",
            "-an",
            "-f",
            "null",
            "-",
        ]
    )
    if proc.returncode:
        raise RuntimeError(f"Black detection failed: {proc.stderr[-500:]}")
    events: list[dict[str, float]] = []
    pattern = re.compile(r"black_start:([0-9.]+)\s+black_end:([0-9.]+)\s+black_duration:([0-9.]+)")
    for m in pattern.finditer(proc.stderr):
        events.append(
            {
                "start": round(float(m.group(1)), 3),
                "end": round(float(m.group(2)), 3),
                "duration": round(float(m.group(3)), 3),
            }
        )
    return events


def detect_loudness(video_path: Path) -> dict[str, Any]:
    ffmpeg = require_tool("ffmpeg")
    proc = run_cmd(
        [
            ffmpeg,
            "-hide_banner",
            "-i",
            str(video_path),
            "-af",
            "ebur128=peak=true",
            "-vn",
            "-f",
            "null",
            "-",
        ]
    )
    if proc.returncode:
        raise RuntimeError(f"FFmpeg analysis failed: {proc.stderr[-500:]}")
    stderr = proc.stderr or ""
    summary_idx = stderr.rfind("Summary:")
    block = stderr[summary_idx:] if summary_idx != -1 else stderr

    def _extract_float(pattern: str) -> float | None:
        m = re.search(pattern, block, flags=re.IGNORECASE)
        if not m:
            return None
        val_str = m.group(1).strip().lower()
        if "inf" in val_str or "nan" in val_str:
            return None
        try:
            return round(float(val_str), 2)
        except ValueError:
            return None

    integrated_lufs = _extract_float(r"Integrated loudness:.*?I:\s*([+-]?\d+(?:\.\d+)?|-inf)\s*LUFS")
    if integrated_lufs is None:
        integrated_lufs = _extract_float(r"\bI:\s*([+-]?\d+(?:\.\d+)?)\s*LUFS")
    lra_lu = _extract_float(r"\bLRA:\s*([+-]?\d+(?:\.\d+)?)\s*LU")
    true_peak_dbtp = _extract_float(r"True peak:.*?Peak:\s*([+-]?\d+(?:\.\d+)?|-inf)\s*dBFS")
    if true_peak_dbtp is None:
        true_peak_dbtp = _extract_float(r"\bPeak:\s*([+-]?\d+(?:\.\d+)?)\s*dBFS")

    return {
        "integrated_lufs": integrated_lufs,
        "lra_lu": lra_lu,
        "true_peak_dbtp": true_peak_dbtp,
        "parsed": integrated_lufs is not None or true_peak_dbtp is not None,
    }


def detect_freeze_frames(
    video_path: Path,
    duration: float,
    noise_db: float = -60.0,
    min_duration: float = 0.4,
) -> list[dict[str, float]]:
    ffmpeg = require_tool("ffmpeg")
    proc = run_cmd(
        [
            ffmpeg,
            "-hide_banner",
            "-i",
            str(video_path),
            "-vf",
            f"freezedetect=n={noise_db}dB:d={min_duration}",
            "-an",
            "-f",
            "null",
            "-",
        ]
    )
    if proc.returncode:
        raise RuntimeError(f"FFmpeg analysis failed: {proc.stderr[-500:]}")
    stderr = proc.stderr or ""
    events: list[dict[str, float]] = []
    cur_start: float | None = None
    cur_dur: float | None = None
    for line in stderr.splitlines():
        ms = re.search(r"freeze_start:\s*([0-9.]+)", line)
        if ms:
            if cur_start is not None:
                end_v = max(cur_start, duration)
                dur_v = cur_dur if cur_dur is not None else max(0.0, end_v - cur_start)
                events.append(
                    {
                        "start": round(cur_start, 3),
                        "end": round(end_v, 3),
                        "duration": round(dur_v, 3),
                    }
                )
            cur_start = float(ms.group(1))
            cur_dur = None
            continue
        md = re.search(r"freeze_duration:\s*([0-9.]+)", line)
        if md and cur_start is not None:
            cur_dur = float(md.group(1))
            continue
        me = re.search(r"freeze_end:\s*([0-9.]+)", line)
        if me and cur_start is not None:
            end_v = float(me.group(1))
            dur_v = cur_dur if cur_dur is not None else max(0.0, end_v - cur_start)
            events.append(
                {
                    "start": round(cur_start, 3),
                    "end": round(end_v, 3),
                    "duration": round(dur_v, 3),
                }
            )
            cur_start = None
            cur_dur = None

    if cur_start is not None:
        end_v = max(cur_start, duration)
        dur_v = cur_dur if cur_dur is not None else max(0.0, end_v - cur_start)
        events.append(
            {
                "start": round(cur_start, 3),
                "end": round(end_v, 3),
                "duration": round(dur_v, 3),
            }
        )
    return events


def compute_recommended_trim(
    duration: float,
    freeze_segments: list[dict[str, float]],
) -> dict[str, Any]:
    in_sec = 0.0
    out_sec = round(duration, 3)
    reasons: list[str] = []

    if duration <= 0.0:
        return {"in_sec": 0.0, "out_sec": 0.0, "trimmed": False, "reason": "unknown duration"}

    for seg in freeze_segments:
        if seg["start"] <= 0.12 and seg["end"] > in_sec:
            in_sec = seg["end"]
            reasons.append(f"leading freeze 0-{seg['end']:.2f}s")
        if seg["end"] >= duration - 0.15 and seg["start"] < out_sec:
            out_sec = seg["start"]
            reasons.append(f"trailing freeze {seg['start']:.2f}-{seg['end']:.2f}s")

    if out_sec - in_sec < 0.3:
        return {
            "in_sec": 0.0,
            "out_sec": round(duration, 3),
            "trimmed": False,
            "reason": "freeze spans almost entire clip; manual inspection required",
        }

    trimmed = (in_sec > 0.01) or (out_sec < duration - 0.05)
    return {
        "in_sec": round(in_sec, 3),
        "out_sec": round(out_sec, 3),
        "trimmed": trimmed,
        "reason": "; ".join(reasons) if reasons else "clean head/tail",
    }


def analyze_motion_glitches(
    video_path: Path,
    duration: float,
    fps: float,
    freeze_segments: list[dict[str, float]],
    max_frames: int = 1800,
) -> dict[str, Any]:
    ffmpeg = require_tool("ffmpeg")
    w, h = 320, 180
    frame_bytes = w * h
    proc = run_cmd_bytes(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(video_path),
            "-frames:v",
            str(max_frames),
            "-vf",
            f"scale={w}:{h}",
            "-an",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "gray",
            "-",
        ]
    )
    if proc.returncode != 0 or len(proc.stdout) < frame_bytes * 2:
        return {
            "analyzed_frames": 0,
            "median_step": 0.0,
            "phase_ratios": [0.0, 0.0, 0.0, 0.0],
            "judder_detected": False,
            "judder_phase": None,
            "retime_phase": None,
            "repeat_glitches": [],
            "jump_glitches": [],
            "hard_cuts_detected": 0,
            "recommended_trim": compute_recommended_trim(duration, freeze_segments),
        }

    n_frames = len(proc.stdout) // frame_bytes
    usable_bytes = n_frames * frame_bytes
    arr = np.frombuffer(proc.stdout[:usable_bytes], dtype=np.uint8).reshape((n_frames, h, w))
    # Bound scratch space on long clips. Each block retains its first boundary pair.
    diffs = np.empty(n_frames - 1, dtype=np.float32)
    for start in range(0, n_frames - 1, 32):
        stop = min(n_frames - 1, start + 32)
        block = arr[start : stop + 1].astype(np.float32)
        diffs[start:stop] = np.abs(np.diff(block, axis=0)).mean(axis=(1, 2))

    eff_fps = fps if fps > 0 else (n_frames / duration if duration > 0 else 24.0)
    global_med = float(np.median(diffs)) if diffs.size else 0.0
    cut_thresh = max(18.0, 4.5 * global_med)
    is_cut = diffs > cut_thresh
    cut_indices = [int(i) for i in np.where(is_cut)[0]]

    # Partition shots by hard cuts: cut at step i means frame i+1 starts a new shot
    boundaries = [0] + [i + 1 for i in cut_indices] + [n_frames]
    shots = [(boundaries[k], boundaries[k + 1]) for k in range(len(boundaries) - 1)]

    repeat_glitches: list[dict[str, Any]] = []
    jump_glitches: list[dict[str, Any]] = []
    phase_buckets: list[list[float]] = [[], [], [], []]

    for a, b in shots:
        if b - a < 6:
            continue
        dd = diffs[a : b - 1]
        med = float(np.median(dd))
        for j, val in enumerate(dd):
            v = float(val)
            step_idx = a + j
            frame_idx = step_idx + 1
            t_sec = round(frame_idx / eff_fps, 3)

            if med > 1.0:
                if v < 0.12 * med:
                    repeat_glitches.append(
                        {
                            "frame": frame_idx,
                            "time_sec": t_sec,
                            "diff": round(v, 3),
                            "shot_median": round(med, 3),
                        }
                    )
                if v > 2.2 * med and v > 2.5:
                    jump_glitches.append(
                        {
                            "frame": frame_idx,
                            "time_sec": t_sec,
                            "diff": round(v, 3),
                            "shot_median": round(med, 3),
                        }
                    )

            # Local cadence phase ratio (using 2 steps before and 2 steps after within same shot)
            nbrs: list[float] = []
            for offset in (-2, -1, 1, 2):
                nj = j + offset
                if 0 <= nj < len(dd):
                    nbrs.append(float(dd[nj]))
            if len(nbrs) >= 2:
                nbr_mean = max(1e-3, sum(nbrs) / len(nbrs))
                ratio = v / nbr_mean
                phase_buckets[(step_idx + 1) % 4].append(ratio)

    non_cut_diffs = diffs[~is_cut]
    median_step = round(float(np.median(non_cut_diffs)), 3) if non_cut_diffs.size else 0.0
    phase_ratios = [round(float(np.median(b)), 3) if b else 0.0 for b in phase_buckets]
    max_ratio = max(phase_ratios) if any(phase_ratios) else 0.0
    q_max = int(np.argmax(phase_ratios)) if any(phase_ratios) else 0
    judder_detected = (median_step > 0.4) and (max_ratio > 1.35)
    judder_phase = q_max if judder_detected else None
    retime_phase = ((q_max - 1) % 4) if judder_detected else None

    return {
        "analyzed_frames": n_frames,
        "median_step": median_step,
        "phase_ratios": phase_ratios,
        "judder_detected": judder_detected,
        "judder_phase": judder_phase,
        "retime_phase": retime_phase,
        "repeat_glitches": repeat_glitches[:50],
        "repeat_glitch_count": len(repeat_glitches),
        "jump_glitches": jump_glitches[:50],
        "jump_glitch_count": len(jump_glitches),
        "hard_cuts_detected": len(cut_indices),
        "recommended_trim": compute_recommended_trim(duration, freeze_segments),
    }


def build_contact_sheet(
    video_path: Path,
    duration: float,
    out_jpg: Path,
    frames: int = 12,
    cols: int = 4,
    max_width: int = 1600,
) -> bool:
    ffmpeg = require_tool("ffmpeg")
    frames = max(4, min(frames, 24))
    cols = max(2, min(cols, 6))
    rows = math.ceil(frames / cols)
    pad = 6
    tile_w = max(200, (max_width - (cols + 1) * pad) // cols)
    tile_w -= tile_w % 2
    interval = max(duration / frames, 0.2) if duration > 0 else 1.0
    fps_expr = f"1/{interval:.4f}"

    vf = (
        f"fps={fps_expr},"
        f"scale={tile_w}:-2:flags=lanczos,"
        f"tile={cols}x{rows}:padding=6:margin=6:color=0x18181B"
    )
    proc = run_cmd(
        [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(video_path),
            "-frames:v",
            "1",
            "-vf",
            vf,
            "-q:v",
            "3",
            str(out_jpg),
        ]
    )
    return proc.returncode == 0 and out_jpg.is_file()


def build_clipcheck_sheet(
    video_path: Path,
    duration: float,
    fps: float,
    width: int,
    height: int,
    out_jpg: Path,
    guide_ratio: str | None = None,
    panels: int = 8,
    cols: int = 4,
    max_width: int = 1600,
) -> bool:
    ffmpeg = require_tool("ffmpeg")
    if width <= 0 or height <= 0:
        return False

    panels = 8 if panels != 8 else panels
    rows = math.ceil(panels / cols)
    pad = 8
    tile_w = max(220, (max_width - (cols + 1) * pad) // cols)
    tile_h = max(120, round(tile_w * height / width))

    eff_dur = max(duration, 0.2)
    end_t = max(0.0, eff_dur - (1.0 / max(fps, 24.0)))
    timestamps = [round(float(x), 3) for x in np.linspace(0.0, end_t, panels)]

    guide_val: float | None = None
    if guide_ratio:
        try:
            guide_val = parse_ratio(guide_ratio)
        except ValueError:
            guide_val = None

    font = ImageFont.load_default()
    canvas_w = cols * tile_w + (cols + 1) * pad
    canvas_h = rows * tile_h + (rows + 1) * pad
    canvas = Image.new("RGB", (canvas_w, canvas_h), (24, 24, 27))

    for idx, ts in enumerate(timestamps):
        proc = run_cmd_bytes(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-ss",
                f"{ts:.3f}",
                "-i",
                str(video_path),
                "-frames:v",
                "1",
                "-vf",
                f"scale={tile_w}:{tile_h}:flags=lanczos",
                "-f",
                "image2pipe",
                "-vcodec",
                "png",
                "-",
            ]
        )
        if proc.returncode == 0 and proc.stdout:
            tile = Image.open(io.BytesIO(proc.stdout)).convert("RGB")
            if tile.size != (tile_w, tile_h):
                tile = tile.resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        else:
            tile = Image.new("RGB", (tile_w, tile_h), (40, 40, 45))

        draw = ImageDraw.Draw(tile)
        # Cyan 50% center crosshair
        cx, cy = tile_w // 2, tile_h // 2
        draw.line([(0, cy), (tile_w - 1, cy)], fill=(0, 255, 255), width=1)
        draw.line([(cx, 0), (cx, tile_h - 1)], fill=(0, 255, 255), width=1)

        # Optional guide ratio box in yellow
        if guide_val is not None:
            tile_ratio = tile_w / tile_h
            if guide_val < tile_ratio:
                gw = max(4, round(tile_h * guide_val))
                gh = tile_h - 2
            else:
                gw = tile_w - 2
                gh = max(4, round(tile_w / guide_val))
            gx0 = (tile_w - gw) // 2
            gy0 = (tile_h - gh) // 2
            draw.rectangle([gx0, gy0, gx0 + gw, gy0 + gh], outline=(255, 225, 0), width=2)

        fnum = round(ts * (fps if fps > 0 else 24.0))
        label = f"#{idx + 1} f{fnum} {ts:.2f}s"
        bbox = draw.textbbox((0, 0), label, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.rectangle([4, 4, 12 + tw, 10 + th], fill=(0, 0, 0))
        draw.text((8, 6), label, fill=(255, 255, 255), font=font)

        r_idx = idx // cols
        c_idx = idx % cols
        px = pad + c_idx * (tile_w + pad)
        py = pad + r_idx * (tile_h + pad)
        canvas.paste(tile, (px, py))

    canvas.save(out_jpg, format="JPEG", quality=88)
    return out_jpg.is_file()


def main() -> int:
    parser = argparse.ArgumentParser(description="Video QA & contact sheet generator.")
    parser.add_argument("video", type=Path, help="Input MP4/MOV video file")
    parser.add_argument(
        "--out", type=Path, default=None, help="Output directory for report and contact sheet"
    )
    parser.add_argument(
        "--frames", type=int, default=12, help="Number of frames in contact sheet (default: 12)"
    )
    parser.add_argument("--cols", type=int, default=4, help="Columns in contact sheet (default: 4)")
    parser.add_argument(
        "--require-audio", action="store_true", help="Fail if a sound deliverable lacks an audio stream"
    )
    parser.add_argument("--check-black", action="store_true", help="Run ffmpeg blackdetect scan")
    parser.add_argument(
        "--expect-ratio",
        type=str,
        default=None,
        help="Optional expected aspect ratio e.g. 1:1, 9:16, 16:9",
    )
    parser.add_argument("--skip-loudness", action="store_true", help="Skip ffmpeg ebur128 loudness scan")
    parser.add_argument(
        "--strict-loudness", action="store_true", help="Treat true peak > -0.5 dBTP as error"
    )
    parser.add_argument(
        "--check-motion",
        action="store_true",
        help="Check freeze frames, repeat/jump glitches and 30->24fps judder",
    )
    parser.add_argument(
        "--allow-static",
        action="store_true",
        help="Downgrade excessive freeze/static-slideshow checks from FAIL to WARN",
    )
    parser.add_argument(
        "--max-freeze-ratio",
        type=float,
        default=0.15,
        help="Max allowed frozen fraction before FAIL (default: 0.15)",
    )
    parser.add_argument(
        "--max-mid-freeze",
        type=float,
        default=1.5,
        help="Max allowed non-trailing single freeze in sec before FAIL (default: 1.5)",
    )
    parser.add_argument(
        "--min-median-step",
        type=float,
        default=0.25,
        help="Min allowed median frame-to-frame motion step for clips >3s (default: 0.25)",
    )
    parser.add_argument(
        "--clipcheck",
        action="store_true",
        help="Generate 8-panel anchor/guide clipcheck JPG and enable motion checks",
    )
    parser.add_argument(
        "--guide-ratio",
        type=str,
        default=None,
        help="Optional safe crop overlay ratio on clipcheck e.g. 1:1, 9:16",
    )
    args = parser.parse_args()
    if args.cols <= 0 or args.frames <= 0:
        parser.error("frames and cols must be positive")
    if args.skip_loudness and args.strict_loudness:
        parser.error("strict loudness requires loudness analysis")

    video_path = args.video.resolve()
    if not video_path.is_file():
        print(f"[FAIL] Video not found: {video_path}", file=sys.stderr)
        return 2

    out_dir = args.out.resolve() if args.out else video_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    probe = probe_video(video_path)
    streams = probe.get("streams", [])
    fmt = probe.get("format", {})

    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    issues: list[str] = []
    warnings: list[str] = []

    if not v_stream:
        issues.append("No video stream found.")
        width = height = 0
        fps = 0.0
        v_codec = pix_fmt = ""
        v_dur = 0.0
    else:
        width = int(v_stream.get("width") or 0)
        height = int(v_stream.get("height") or 0)
        fps = parse_fps(v_stream.get("avg_frame_rate") or v_stream.get("r_frame_rate"))
        v_codec = str(v_stream.get("codec_name") or "")
        pix_fmt = str(v_stream.get("pix_fmt") or "")
        v_dur = float(v_stream.get("duration") or fmt.get("duration") or 0.0)

        if width <= 0 or height <= 0:
            issues.append("Invalid video dimensions.")
        if pix_fmt and pix_fmt != "yuv420p":
            warnings.append(
                f"pix_fmt is '{pix_fmt}' (prefer 'yuv420p' for mobile/ecommerce compatibility)."
            )
        if v_codec and v_codec not in {"h264", "hevc", "av1"}:
            warnings.append(f"Video codec is '{v_codec}' (prefer 'h264' for widest compatibility).")
        if args.expect_ratio and width > 0 and height > 0:
            try:
                expected = parse_ratio(args.expect_ratio)
                actual = width / height
                if abs(actual - expected) / expected > 0.03:
                    issues.append(
                        f"Aspect ratio mismatch: got {width}x{height} ({actual:.3f}), expected {args.expect_ratio} ({expected:.3f})."
                    )
            except ValueError:
                issues.append(f"Invalid --expect-ratio '{args.expect_ratio}'.")

    a_codec = str(a_stream.get("codec_name") or "") if a_stream else None
    a_dur = float(a_stream.get("duration") or v_dur) if a_stream else None
    sync_delta = None
    if a_stream and a_dur is not None and v_dur > 0:
        sync_delta = round(abs(v_dur - a_dur), 3)
        if sync_delta > 0.25:
            issues.append(f"Audio/video duration delta {sync_delta}s exceeds 0.25s threshold.")
    elif not a_stream:
        if args.require_audio:
            issues.append("Required audio stream missing.")
        else:
            warnings.append(
                "No audio stream present (acceptable only for intentionally silent exports)."
            )

    loudness_info: dict[str, Any] | None = None
    if a_stream and not args.skip_loudness:
        loudness_info = detect_loudness(video_path)
        lufs = loudness_info.get("integrated_lufs")
        peak = loudness_info.get("true_peak_dbtp")
        if lufs is None or peak is None:
            (issues if args.strict_loudness or args.require_audio else warnings).append(
                "Audio may be silent or loudness measurements incomplete. Check playback."
            )
        if lufs is not None and (lufs < -18.0 or lufs > -11.0):
            warnings.append(
                f"Integrated loudness {lufs} LUFS outside target [-18.0, -11.0] (ideal -14 ± 2 LUFS)."
            )
        if peak is not None:
            if peak > 0.0:
                issues.append(f"Audio true peak {peak} dBTP > 0.0 dBFS (digital clipping).")
            elif peak > -0.5:
                msg = f"Audio true peak {peak} dBTP exceeds -0.5 dBTP headroom target."
                if args.strict_loudness:
                    issues.append(msg)
                else:
                    warnings.append(msg)

    black_events: list[dict[str, float]] = []
    if args.check_black:
        black_events = detect_black_frames(video_path)
        if black_events:
            warnings.append(f"Detected {len(black_events)} black-frame segment(s) >= 0.5s.")

    run_motion = args.check_motion or args.clipcheck
    freeze_events: list[dict[str, float]] = []
    motion_info: dict[str, Any] | None = None
    if run_motion and v_stream:
        freeze_events = detect_freeze_frames(video_path, duration=v_dur)
        freeze_total_sec = round(sum(seg["duration"] for seg in freeze_events), 3)
        freeze_ratio = round(freeze_total_sec / v_dur, 4) if v_dur > 0 else 0.0
        mid_freezes = [
            seg
            for seg in freeze_events
            if seg["end"] < (v_dur - 0.20) and seg["duration"] >= args.max_mid_freeze
        ]
        if freeze_events:
            warnings.append(
                f"Detected {len(freeze_events)} freeze segment(s) >= 0.4s "
                f"(total {freeze_total_sec:.2f}s / {freeze_ratio * 100:.1f}% of duration)."
            )
        motion_info = analyze_motion_glitches(
            video_path, duration=v_dur, fps=fps, freeze_segments=freeze_events
        )
        scanned = motion_info["analyzed_frames"]
        if not scanned:
            issues.append("Cannot analyze motion. Check decoding and video length.")
        elif fps and scanned + 1 < v_dur * fps:
            warnings.append(f"Motion step analysis covers only the first {scanned} frames.")
        motion_info["freeze_total_sec"] = freeze_total_sec
        motion_info["freeze_ratio"] = freeze_ratio
        motion_info["mid_freeze_violations"] = mid_freezes

        if not args.allow_static:
            if mid_freezes:
                issues.append(
                    f"Mid-video freeze violation: {len(mid_freezes)} non-trailing freeze segment(s) >= {args.max_mid_freeze}s "
                    f"(worst {max(s['duration'] for s in mid_freezes):.2f}s)."
                )
            if v_dur > 3.0 and freeze_ratio > args.max_freeze_ratio:
                issues.append(
                    f"Excessive freeze ratio: {freeze_total_sec:.2f}s / {v_dur:.2f}s ({freeze_ratio * 100:.1f}%) "
                    f"exceeds {args.max_freeze_ratio * 100:.0f}% commercial video limit."
                )
            med_step = float(motion_info.get("median_step") or 0.0)
            if v_dur > 3.0 and med_step < args.min_median_step:
                issues.append(
                    f"Static slideshow detected: median motion step {med_step:.3f} < {args.min_median_step:.2f} "
                    f"(video lacks real camera or subject motion)."
                )

        if motion_info.get("judder_detected"):
            warnings.append(
                f"Periodic 30->24fps judder detected (phase {motion_info['judder_phase']}, "
                f"retime_phase {motion_info['retime_phase']}, ratios {motion_info['phase_ratios']})."
            )
        if motion_info.get("repeat_glitch_count", 0) > 0:
            warnings.append(
                f"Detected {motion_info['repeat_glitch_count']} in-shot repeat/stutter frame(s)."
            )
        if motion_info.get("jump_glitch_count", 0) > 0:
            warnings.append(
                f"Detected {motion_info['jump_glitch_count']} in-shot jump artifact frame(s)."
            )

    contact_sheet_path = out_dir / f"{video_path.stem}_qa_sheet.jpg"
    sheet_ok = build_contact_sheet(
        video_path,
        duration=v_dur,
        out_jpg=contact_sheet_path,
        frames=args.frames,
        cols=args.cols,
    )
    if not sheet_ok:
        issues.append("Failed to generate contact sheet JPG.")

    clipcheck_path: Path | None = None
    clipcheck_ok = False
    if args.clipcheck and v_stream:
        clipcheck_path = out_dir / f"{video_path.stem}_clipcheck.jpg"
        clipcheck_ok = build_clipcheck_sheet(
            video_path,
            duration=v_dur,
            fps=fps,
            width=width,
            height=height,
            out_jpg=clipcheck_path,
            guide_ratio=args.guide_ratio,
        )
        if not clipcheck_ok:
            warnings.append("Failed to generate 8-panel clipcheck JPG.")

    digest = hashlib.sha256()
    with video_path.open("rb") as src:
        for chunk in iter(lambda: src.read(1024 * 1024), b""):
            digest.update(chunk)
    report = {
        "file": str(video_path),
        "sha256": digest.hexdigest(),
        "scope": "mechanical_only",
        "options": {k: v for k, v in vars(args).items() if k not in ("video", "out")},
        "manual_review": {"continuous_playback": None, "listening": None},
        "require_audio": args.require_audio,
        "size_mb": round(video_path.stat().st_size / (1024 * 1024), 2),
        "duration_sec": round(v_dur, 3),
        "width": width,
        "height": height,
        "fps": fps,
        "video_codec": v_codec,
        "pix_fmt": pix_fmt,
        "audio_codec": a_codec,
        "audio_duration_sec": round(a_dur, 3) if a_dur is not None else None,
        "av_sync_delta_sec": sync_delta,
        "loudness": loudness_info,
        "black_segments": black_events,
        "freeze_segments": freeze_events,
        "motion": motion_info,
        "contact_sheet": str(contact_sheet_path) if sheet_ok else None,
        "clipcheck_sheet": str(clipcheck_path) if clipcheck_ok else None,
        "issues": issues,
        "warnings": warnings,
        "passed": len(issues) == 0,
    }

    report_path = out_dir / f"{video_path.stem}_qa_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    status = "PASS" if report["passed"] else "FAIL"
    loud_str = ""
    if loudness_info and loudness_info.get("integrated_lufs") is not None:
        loud_str = (
            f" | {loudness_info['integrated_lufs']} LUFS (TP {loudness_info['true_peak_dbtp']} dBTP)"
        )
    print(
        f"[{status}] {video_path.name} | {width}x{height} @ {fps}fps | {report['duration_sec']}s | {report['size_mb']}MB{loud_str}"
    )
    print(f"Report: {report_path}")
    if sheet_ok:
        print(f"Sheet : {contact_sheet_path}")
    if clipcheck_ok and clipcheck_path:
        print(f"Clip  : {clipcheck_path}")
    for w in warnings:
        print(f"  [WARN] {w}")
    for e in issues:
        print(f"  [ERR]  {e}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        raise SystemExit(2)
