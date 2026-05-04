"""Parse free-text edit instructions into concrete pipeline flags (offline, keyword-based)."""

from __future__ import annotations

from dataclasses import dataclass

from app.config import MUSIC_VOLUME, SILENCE_MIN_DURATION, SILENCE_NOISE_DB


@dataclass
class EditPreferences:
    """Resolved editing options from user text + defaults."""

    use_music: bool = True
    use_silence_cuts: bool = True
    trim_merged_silence: bool = False
    music_volume: float = MUSIC_VOLUME
    silence_noise_db: float = SILENCE_NOISE_DB
    silence_min_duration: float = SILENCE_MIN_DURATION


def _contains_any(hay: str, needles: tuple[str, ...]) -> bool:
    return any(n in hay for n in needles)


def parse_edit_instructions(text: str, *, clip_count: int) -> EditPreferences:
    """
    clip_count: number of uploaded clips (order preserved when merging).

    Defaults:
    - One clip: trim silence + add music (no wipes or effects).
    - Several clips: merge in order + add music; no silence pass unless the
      user asks to trim silence on the combined video.

    Recognized phrases (case-insensitive, partial match):
    - Turn off music: "no music", "without music", "skip music", "mute music", …
    - Keep whole video(s): "don't cut", "no cuts", "just music", "only music", …
    - After merging several clips, also trim silence: "trim silence", "cut pauses", …
    - More aggressive silence removal: "aggressive", "tight", "cut more", …
    - Gentler cuts: "gentle", "don't cut much", …
    - Quieter / louder bed: "quiet music", "louder music", …
    """
    t = " ".join(text.lower().split())
    prefs = EditPreferences()

    if clip_count > 1:
        prefs.use_silence_cuts = False
        prefs.trim_merged_silence = _contains_any(
            t,
            (
                "trim silence",
                "cut silence",
                "remove silence",
                "remove pauses",
                "cut pauses",
                "dead air",
                "tighten the video",
                "tighten video",
            ),
        )

    if _contains_any(
        t,
        (
            "no music",
            "without music",
            "no background music",
            "mute music",
            "no soundtrack",
            "skip music",
            "don't add music",
            "dont add music",
        ),
    ):
        prefs.use_music = False

    if _contains_any(
        t,
        (
            "no cut",
            "no cuts",
            "don't cut",
            "dont cut",
            "do not cut",
            "keep full",
            "full length",
            "full video",
            "don't trim",
            "dont trim",
            "no trimming",
            "only music",
            "just music",
            "music only",
            "leave everything",
            "keep everything",
            "don't edit video",
            "dont edit video",
            "no editing",
            "don't remove anything",
            "dont remove anything",
            "keep all footage",
        ),
    ):
        prefs.use_silence_cuts = False
        prefs.trim_merged_silence = False

    if _contains_any(t, ("aggressive", "tight edit", "cut more", "more cuts", "remove dead air")):
        prefs.silence_min_duration = min(prefs.silence_min_duration, 0.35)
        prefs.silence_noise_db = min(prefs.silence_noise_db, -32.0)

    if _contains_any(t, ("gentle", "don't cut much", "dont cut much", "minimal cuts", "light touch")):
        prefs.silence_min_duration = max(prefs.silence_min_duration, 0.65)

    if _contains_any(t, ("quiet music", "softer music", "low music", "subtle music")):
        prefs.music_volume = min(0.2, prefs.music_volume * 0.55)
    if _contains_any(t, ("louder music", "more music", "stronger music")):
        prefs.music_volume = min(0.35, max(prefs.music_volume, 0.18) * 1.35)

    return prefs
