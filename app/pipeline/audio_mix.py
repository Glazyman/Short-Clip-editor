"""Mix a background music track under the video's audio."""

import random
from pathlib import Path

from moviepy.audio.AudioClip import CompositeAudioClip
from moviepy.audio.fx.all import audio_loop, volumex
from moviepy.editor import AudioFileClip, VideoFileClip


def list_library_tracks(music_dir: Path) -> list[str]:
    names: list[str] = []
    for pat in ("*.mp3", "*.MP3", "*.wav", "*.WAV", "*.m4a", "*.M4A"):
        names.extend(sorted(p.name for p in music_dir.glob(pat)))
    return sorted(set(names))


def pick_random_mp3(music_dir: Path) -> Path:
    files = list_library_tracks(music_dir)
    paths = [music_dir / n for n in files]
    paths = [p for p in paths if p.is_file()]
    if not paths:
        raise FileNotFoundError(
            f"No audio files in {music_dir}. Add .mp3 / .wav / .m4a or upload your own."
        )
    return random.choice(paths)


def safe_library_track(music_dir: Path, basename: str) -> Path:
    """Resolve a single-level library filename (no path traversal)."""
    name = Path(basename).name
    if not name or name != basename or "/" in basename or "\\" in basename:
        raise ValueError("Invalid music file name")
    p = (music_dir / name).resolve()
    root = music_dir.resolve()
    if root not in p.parents and p != root:
        raise ValueError("Invalid music path")
    if not p.is_file():
        raise FileNotFoundError(f"Music not found: {name}")
    return p


def resolve_music_track(
    music_dir: Path,
    *,
    use_music: bool,
    mode: str,
    library_name: str | None,
    uploaded_file: Path | None,
) -> Path | None:
    """
    mode: random | library | upload | none
    Returns path to audio file, or None if no background music.
    """
    if not use_music or mode == "none":
        return None
    if mode == "upload" and uploaded_file is not None and uploaded_file.is_file():
        return uploaded_file
    if mode == "library" and library_name:
        return safe_library_track(music_dir, library_name)
    return pick_random_mp3(music_dir)


def add_background_music(
    video: VideoFileClip,
    music_path: str | Path,
    music_volume: float = 0.12,
) -> VideoFileClip:
    """Return a new clip with composite audio (original + quiet looped music). Close the returned clip to release file handles."""
    music = AudioFileClip(str(music_path))
    looped = music.fx(audio_loop, duration=video.duration)
    quiet = looped.fx(volumex, music_volume)
    base = video.audio
    if base is None:
        merged = quiet
    else:
        merged = CompositeAudioClip([base, quiet])
    return video.set_audio(merged.set_duration(video.duration))
