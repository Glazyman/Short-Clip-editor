"""Detect silent intervals via ffmpeg silencedetect and compute keep segments."""

import re
import subprocess
from pathlib import Path


def _parse_silencedetect(stderr: str) -> list[tuple[float, float]]:
    """Return list of (silence_start, silence_end)."""
    starts = [float(m.group(1)) for m in re.finditer(r"silence_start:\s*([\d.]+)", stderr)]
    ends = [float(m.group(1)) for m in re.finditer(r"silence_end:\s*([\d.]+)", stderr)]
    pairs: list[tuple[float, float]] = []
    for i, s in enumerate(starts):
        if i < len(ends):
            e = ends[i]
            if e > s:
                pairs.append((s, e))
    return pairs


def _merge_intervals(intervals: list[tuple[float, float]]) -> list[tuple[float, float]]:
    if not intervals:
        return []
    intervals = sorted(intervals, key=lambda x: x[0])
    merged = [intervals[0]]
    for s, e in intervals[1:]:
        ps, pe = merged[-1]
        if s <= pe:
            merged[-1] = (ps, max(pe, e))
        else:
            merged.append((s, e))
    return merged


def detect_silence_intervals(
    video_path: str | Path,
    noise_db: float = -30.0,
    min_duration: float = 0.5,
) -> list[tuple[float, float]]:
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(video_path),
        "-af",
        f"silencedetect=noise={noise_db}dB:d={min_duration}",
        "-f",
        "null",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    stderr = proc.stderr or ""
    return _merge_intervals(_parse_silencedetect(stderr))


def keep_segments(
    duration: float,
    silence: list[tuple[float, float]],
    min_keep: float = 0.2,
) -> list[tuple[float, float]]:
    """Invert silence ranges into keep ranges within [0, duration]."""
    if duration <= 0:
        return []
    silence = [(max(0, s), min(duration, e)) for s, e in silence if e > 0 and s < duration]
    silence = [(s, e) for s, e in silence if e > s]
    silence.sort(key=lambda x: x[0])
    keeps: list[tuple[float, float]] = []
    cur = 0.0
    for s, e in silence:
        if s > cur + min_keep:
            keeps.append((cur, s))
        elif s > cur:
            keeps.append((cur, s))
        cur = max(cur, e)
    if duration > cur + min_keep:
        keeps.append((cur, duration))
    elif duration > cur:
        keeps.append((cur, duration))
    return [(s, e) for s, e in keeps if e - s >= min_keep]
