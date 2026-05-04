from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import Any

from app.models import JobStatus, PostPlatform, PostResult


@dataclass
class JobRecord:
    id: str
    status: JobStatus
    upload_paths: list[Path]
    instructions: str = ""
    source_paths: list[Path] = field(default_factory=list)
    target_w: int = 1080
    target_h: int = 1920
    aspect_preset: str = "9:16"
    music_mode: str = "random"  # random | library | upload | none
    music_library_name: str | None = None
    custom_music_upload: Path | None = None
    output_path: Path | None = None
    work_dir: Path | None = None
    error: str | None = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    post_targets: list[str] = field(default_factory=list)
    caption: str = ""
    post_results: list[PostResult] = field(default_factory=list)


_lock = Lock()
_jobs: dict[str, JobRecord] = {}


def register_job(
    job_id: str,
    upload_paths: list[Path],
    caption: str = "",
    post_targets: list[str] | None = None,
    instructions: str = "",
    target_w: int = 1080,
    target_h: int = 1920,
    aspect_preset: str = "9:16",
    music_mode: str = "random",
    music_library_name: str | None = None,
    custom_music_upload: Path | None = None,
) -> JobRecord:
    rec = JobRecord(
        id=job_id,
        status=JobStatus.pending,
        upload_paths=list(upload_paths),
        instructions=instructions or "",
        caption=caption or "",
        post_targets=list(post_targets or []),
        target_w=target_w,
        target_h=target_h,
        aspect_preset=aspect_preset,
        music_mode=music_mode,
        music_library_name=music_library_name,
        custom_music_upload=custom_music_upload,
    )
    with _lock:
        _jobs[job_id] = rec
    return rec


def get_job(job_id: str) -> JobRecord | None:
    with _lock:
        return _jobs.get(job_id)


def update_job(job_id: str, **kwargs: Any) -> None:
    with _lock:
        rec = _jobs.get(job_id)
        if not rec:
            return
        for k, v in kwargs.items():
            setattr(rec, k, v)


def parse_post_targets(raw: list[str] | None) -> list[str]:
    if not raw:
        return []
    allowed = {p.value for p in PostPlatform}
    return [x for x in raw if x in allowed]
