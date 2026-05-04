from pathlib import Path

from fastapi import APIRouter

from app.config import MUSIC_DIR
from app.pipeline.audio_mix import list_library_tracks

router = APIRouter(prefix="/api/music", tags=["music"])


@router.get("/list")
def list_music():
    """Basenames of tracks in the music library folder (flat directory)."""
    if not MUSIC_DIR.is_dir():
        return {"files": []}
    return {"files": list_library_tracks(Path(MUSIC_DIR))}
