"""End-to-end processing: normalize, optional silence trim, optional music — no wipes."""

from pathlib import Path

# MoviePy 1.0 + Pillow 10+ (must run before moviepy.video.fx.resize imports)
from PIL import Image

if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.Resampling.LANCZOS  # type: ignore[attr-defined]

from moviepy.editor import VideoFileClip, concatenate_videoclips

from app.config import MIN_KEEP_SEGMENT, MUSIC_DIR
from app.pipeline.aspect import normalize_video
from app.pipeline.audio_mix import add_background_music, resolve_music_track
from app.pipeline.instructions import EditPreferences
from app.pipeline.jumpcut import concat_segments
from app.pipeline.silence import detect_silence_intervals, keep_segments


def _write_output(writer: VideoFileClip, out_tmp: Path, output_path: Path) -> None:
    writer.write_videofile(
        str(out_tmp),
        codec="libx264",
        audio_codec="aac",
        preset="medium",
        threads=4,
        logger=None,
    )
    if output_path.exists():
        output_path.unlink()
    out_tmp.rename(output_path)


def process_job_single(
    upload_path: str | Path,
    output_path: str | Path,
    work_dir: str | Path | None,
    prefs: EditPreferences,
    target_w: int,
    target_h: int,
    music_track: Path | None,
) -> None:
    """One clip: normalize → optional silence trim → optional music → mp4."""
    upload_path = Path(upload_path)
    output_path = Path(output_path)
    work_dir = Path(work_dir) if work_dir else output_path.parent / "work"
    work_dir.mkdir(parents=True, exist_ok=True)
    norm_path = work_dir / "normalized.mp4"
    out_tmp = work_dir / "out_tmp.mp4"

    normalize_video(upload_path, norm_path, target_w, target_h)

    clip = VideoFileClip(str(norm_path))
    timeline = clip
    made_concat = False
    writer: VideoFileClip | None = None

    try:
        if prefs.use_silence_cuts:
            silence = detect_silence_intervals(
                norm_path,
                noise_db=prefs.silence_noise_db,
                min_duration=prefs.silence_min_duration,
            )
            duration = float(clip.duration)
            segments = keep_segments(
                duration,
                silence,
                min_keep=MIN_KEEP_SEGMENT,
            )
            if not segments:
                segments = [(0.0, duration)]
            timeline = concat_segments(clip, segments)
            made_concat = timeline is not clip

        if prefs.use_music and music_track is not None:
            writer = add_background_music(timeline, music_track, prefs.music_volume)
        else:
            writer = timeline

        _write_output(writer, out_tmp, output_path)
    finally:
        if writer is not None:
            try:
                writer.close()
            except Exception:
                pass
        if made_concat:
            try:
                timeline.close()
            except Exception:
                pass
        try:
            clip.close()
        except Exception:
            pass


def process_job_merge(
    upload_paths: list[str | Path],
    output_path: str | Path,
    work_dir: str | Path | None,
    prefs: EditPreferences,
    target_w: int,
    target_h: int,
    music_track: Path | None,
) -> None:
    """
    Several clips: normalize each, concatenate in order, optional silence trim on
    the merged file, optional music.
    """
    paths = [Path(p) for p in upload_paths]
    if not paths:
        raise ValueError("At least one video is required")
    output_path = Path(output_path)
    work_dir = Path(work_dir) if work_dir else output_path.parent / "work"
    work_dir.mkdir(parents=True, exist_ok=True)
    out_tmp = work_dir / "out_tmp.mp4"

    norm_paths: list[Path] = []
    for i, p in enumerate(paths):
        np = work_dir / f"norm_{i}.mp4"
        normalize_video(p, np, target_w, target_h)
        norm_paths.append(np)

    clips: list[VideoFileClip] = []
    merged: VideoFileClip | None = None
    post_merge: VideoFileClip | None = None
    trimmed: VideoFileClip | None = None
    writer: VideoFileClip | None = None

    try:
        for np in norm_paths:
            clips.append(VideoFileClip(str(np)))
        merged = concatenate_videoclips(clips, method="compose")

        if prefs.trim_merged_silence:
            merged_path = work_dir / "merged_pre_trim.mp4"
            merged.write_videofile(
                str(merged_path),
                codec="libx264",
                audio_codec="aac",
                preset="medium",
                threads=4,
                logger=None,
            )
            try:
                merged.close()
            except Exception:
                pass
            merged = None
            for c in clips:
                try:
                    c.close()
                except Exception:
                    pass
            clips.clear()

            post_merge = VideoFileClip(str(merged_path))
            silence = detect_silence_intervals(
                merged_path,
                noise_db=prefs.silence_noise_db,
                min_duration=prefs.silence_min_duration,
            )
            duration = float(post_merge.duration)
            segments = keep_segments(
                duration,
                silence,
                min_keep=MIN_KEEP_SEGMENT,
            )
            if not segments:
                segments = [(0.0, duration)]
            trimmed = concat_segments(post_merge, segments)
            base = trimmed
        else:
            base = merged

        if prefs.use_music and music_track is not None:
            writer = add_background_music(base, music_track, prefs.music_volume)
        else:
            writer = base

        _write_output(writer, out_tmp, output_path)
    finally:
        if writer is not None:
            try:
                writer.close()
            except Exception:
                pass
        if trimmed is not None:
            try:
                trimmed.close()
            except Exception:
                pass
        if post_merge is not None:
            try:
                post_merge.close()
            except Exception:
                pass
        if merged is not None and merged is not writer:
            try:
                merged.close()
            except Exception:
                pass
        for c in clips:
            try:
                c.close()
            except Exception:
                pass


def process_job(
    upload_path: str | Path,
    output_path: str | Path,
    work_dir: str | Path | None = None,
    prefs: EditPreferences | None = None,
) -> None:
    from app.pipeline.instructions import parse_edit_instructions

    p = prefs or parse_edit_instructions("", clip_count=1)
    mt = resolve_music_track(MUSIC_DIR, use_music=p.use_music, mode="random", library_name=None, uploaded_file=None)
    process_job_single(upload_path, output_path, work_dir, p, 1080, 1920, mt)


def process_job_quick(
    upload_paths: list[str | Path],
    output_path: str | Path,
    work_dir: str | Path | None = None,
    prefs: EditPreferences | None = None,
) -> None:
    from app.pipeline.instructions import parse_edit_instructions

    paths = [Path(x) for x in upload_paths]
    p = prefs or parse_edit_instructions("", clip_count=len(paths))
    mt = resolve_music_track(MUSIC_DIR, use_music=p.use_music, mode="random", library_name=None, uploaded_file=None)
    process_job_merge(paths, output_path, work_dir, p, 1080, 1920, mt)
