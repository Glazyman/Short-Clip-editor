"""Concatenate keep segments from a VideoFileClip."""

from moviepy.editor import VideoFileClip, concatenate_videoclips


def concat_segments(clip: VideoFileClip, segments: list[tuple[float, float]]):
    """Return a new concatenated clip; caller owns lifecycle (close parts when dropping reference)."""
    if not segments:
        return clip.subclip(0, min(0.1, clip.duration))
    parts = [clip.subclip(s, e) for s, e in segments]
    return concatenate_videoclips(parts, method="compose")
