"""Normalize video to a target resolution (center crop / cover)."""

from pathlib import Path

# MoviePy 1.0 + Pillow 10+ compatibility
from PIL import Image

if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.Resampling.LANCZOS  # type: ignore[attr-defined]

from moviepy.editor import VideoFileClip


def normalize_video(
    input_path: str | Path,
    output_path: str | Path,
    target_w: int = 1080,
    target_h: int = 1920,
) -> None:
    """
    Scale to cover target frame, center crop to exact target_w x target_h.
    Writes a new mp4 file (re-encoded).
    """
    input_path = str(input_path)
    output_path = str(output_path)
    clip = VideoFileClip(input_path)
    resized = None
    cropped = None
    try:
        w, h = clip.size
        tw, th = int(target_w), int(target_h)
        scale = max(tw / w, th / h)
        nw, nh = int(w * scale), int(h * scale)
        resized = clip.resize((nw, nh))
        x_off = (nw - tw) // 2
        y_off = (nh - th) // 2
        cropped = resized.crop(x1=x_off, y1=y_off, x2=x_off + tw, y2=y_off + th)
        cropped.write_videofile(
            output_path,
            codec="libx264",
            audio_codec="aac",
            preset="medium",
            threads=4,
            logger=None,
        )
    finally:
        for c in (cropped, resized, clip):
            if c is not None:
                try:
                    c.close()
                except Exception:
                    pass


def normalize_to_916(input_path: str | Path, output_path: str | Path) -> None:
    """Default vertical 9:16 (1080×1920)."""
    normalize_video(input_path, output_path, 1080, 1920)
