"""Compare an exported video to a straight-cut edit pack. Run ffprobe on each file.
Use only when clips are already trimmed and concatenate without overlaps or retiming.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


def probe(path, kind):
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise ValueError("Required tool 'ffprobe' not found on PATH.")
    res = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            kind + ":0",
            "-show_entries",
            "stream=avg_frame_rate,nb_frames,duration",
            "-of",
            "json",
            str(path),
        ],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.returncode:
        raise ValueError(f"cannot read {path.name}")
    streams = json.loads(res.stdout)["streams"]
    if not streams:
        raise ValueError(f"no {kind} stream in {path.name}")
    return streams[0]


def timestamps(path):
    text = path.read_text(encoding="utf-8-sig")
    times = []

    def sec(value):
        h, m, s = value.replace(",", ".").split(":")
        if int(m) >= 60 or Fraction(s) >= 60:
            raise ValueError("invalid SRT minute or second")
        return 3600 * int(h) + 60 * int(m) + Fraction(s)

    for line in text.splitlines():
        if "-->" in line:
            match = re.fullmatch(r"(\d+:\d\d:\d\d[.,]\d+)\s+-->\s+(\d+:\d\d:\d\d[.,]\d+)", line.strip())
            if not match:
                raise ValueError("invalid SRT time")
            times.append(tuple(map(sec, match.groups())))
    if not times:
        raise ValueError("empty SRT")
    return times


def compare(video, clips, stems, cues, audio):
    fps = Fraction(video["avg_frame_rate"])
    if video.get("nb_frames") in (None, "", "N/A"):
        raise ValueError("video stream is missing nb_frames metadata")
    count = int(video["nb_frames"])
    if not clips or fps <= 0 or count <= 0:
        raise ValueError("need non-empty constant-frame-rate tracks")
    if any(Fraction(c["avg_frame_rate"]) != fps for c in clips):
        raise ValueError("frame rates differ, supply a normalized timeline")
    if any(c.get("nb_frames") in (None, "", "N/A") or int(c["nb_frames"]) <= 0 for c in clips):
        raise ValueError("empty clip or missing nb_frames metadata")
    expected = sum(int(c["nb_frames"]) for c in clips)
    end = Fraction(count, 1) / fps
    issues = []
    if count != expected:
        issues.append("frame count differs from sum of clips")
    for name, track in [("audio", audio)] + list(stems):
        if abs(Fraction(track["duration"]) - end) > 1 / fps:
            issues.append(name + " duration differs by more than one frame")
    for i, (a, b) in enumerate(cues):
        if a < 0 or a >= b or b > end + Fraction(1, 1000) or (i and a < cues[i - 1][1]):
            issues.append(f"check subtitle {i + 1}")
    return {
        "scope": "straight_cut_only",
        "frames": count,
        "edit_frames": expected,
        "fps": str(fps),
        "seconds": round(float(end), 4),
        "clips": len(clips),
        "cues": len(cues),
        "issues": issues,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--clips", type=Path, required=True)
    parser.add_argument("--srt", type=Path)
    parser.add_argument("--stem", type=Path, action="append", default=[])
    opt = parser.parse_args()
    try:
        files = sorted(
            p for p in opt.clips.iterdir() if p.is_file() and p.suffix.lower() in (".mp4", ".mov")
        )
        data = compare(
            probe(opt.video, "v"),
            [probe(p, "v") for p in files],
            [(p.name, probe(p, "a")) for p in opt.stem],
            timestamps(opt.srt) if opt.srt else [],
            probe(opt.video, "a"),
        )
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 1 if data["issues"] else 0
    except (KeyError, ValueError, OSError, ZeroDivisionError) as exc:
        print(json.dumps({"error": str(exc), "scope": "unverified"}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    sys.exit(main())
