import json
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.config import MAX_UPLOAD_MB, MUSIC_DIR, OUTPUT_DIR, UPLOAD_DIR
from app.jobs import JobStatus, get_job, parse_post_targets, register_job, update_job
from app.models import JobCreateResponse, JobStatusResponse, PostResult
from app.pipeline.audio_mix import resolve_music_track
from app.pipeline.instructions import parse_edit_instructions
from app.pipeline.run import process_job_merge, process_job_single
from app.social.publish import publish_all

router = APIRouter(prefix="/api/jobs", tags=["jobs"])

_executor = ThreadPoolExecutor(max_workers=2)

ALLOWED_EXT = {".mp4", ".mov", ".webm", ".mkv"}
ALLOWED_MUSIC = {".mp3", ".wav", ".m4a"}
MAX_FILES = 15
MAX_INSTRUCTIONS_LEN = 4000
MAX_MUSIC_UPLOAD_MB = 40

ASPECT_PRESETS: dict[str, tuple[int, int]] = {
    "9:16": (1080, 1920),
    "1:1": (1080, 1080),
    "16:9": (1920, 1080),
    "4:5": (1080, 1350),
}


def _parse_target_size(
    aspect: str,
    target_width: int | None,
    target_height: int | None,
) -> tuple[int, int, str]:
    key = (aspect or "9:16").strip().lower()
    if key == "custom":
        if target_width is None or target_height is None:
            raise HTTPException(400, "Custom size requires target_width and target_height")
        if not (240 <= target_width <= 3840 and 240 <= target_height <= 3840):
            raise HTTPException(400, "Width and height must be between 240 and 3840")
        return target_width, target_height, "custom"
    if key in ASPECT_PRESETS:
        w, h = ASPECT_PRESETS[key]
        return w, h, key
    return ASPECT_PRESETS["9:16"][0], ASPECT_PRESETS["9:16"][1], "9:16"


def _music_mode(s: str) -> str:
    v = (s or "random").strip().lower()
    if v not in ("random", "library", "upload", "none"):
        return "random"
    return v


def _run_pipeline(job_id: str) -> None:
    rec = get_job(job_id)
    if not rec:
        return
    update_job(job_id, status=JobStatus.processing, error=None, post_results=[])
    out_dir = OUTPUT_DIR / job_id
    work_dir = out_dir / "work"
    out_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)
    output_path = out_dir / "output.mp4"

    if not rec.source_paths:
        if not rec.upload_paths:
            update_job(job_id, status=JobStatus.error, error="No source videos available.")
            return
        sources: list[Path] = []
        for i, p in enumerate(rec.upload_paths):
            if not p.is_file():
                continue
            suf = p.suffix.lower() or ".mp4"
            dest = out_dir / f"source_{i}{suf}"
            shutil.copy2(p, dest)
            sources.append(dest)
        if not sources:
            update_job(job_id, status=JobStatus.error, error="Could not copy uploaded videos.")
            return
        update_job(job_id, source_paths=sources)

    rec = get_job(job_id)
    assert rec is not None
    clip_sources = list(rec.source_paths)
    for sp in clip_sources:
        if not sp.is_file():
            update_job(
                job_id,
                status=JobStatus.error,
                error="A saved source video is missing. Upload again.",
            )
            return

    prefs = parse_edit_instructions(rec.instructions, clip_count=len(clip_sources))
    if rec.music_mode == "none":
        prefs.use_music = False

    music_upload_copy: Path | None = None
    if rec.music_mode == "upload":
        if not rec.custom_music_upload or not rec.custom_music_upload.is_file():
            update_job(
                job_id,
                status=JobStatus.error,
                error="Music mode is “upload your own” but no music file was provided.",
            )
            return
        ext = rec.custom_music_upload.suffix.lower()
        if ext not in ALLOWED_MUSIC:
            update_job(job_id, status=JobStatus.error, error="Music must be .mp3, .wav, or .m4a")
            return
        music_upload_copy = work_dir / f"user_music{ext}"
        shutil.copy2(rec.custom_music_upload, music_upload_copy)

    music_track: Path | None = None
    if prefs.use_music:
        if rec.music_mode == "upload":
            music_track = music_upload_copy
        else:
            music_track = resolve_music_track(
                Path(MUSIC_DIR),
                use_music=True,
                mode=rec.music_mode,
                library_name=rec.music_library_name,
                uploaded_file=None,
            )

    tw, th = rec.target_w, rec.target_h

    try:
        if len(clip_sources) == 1:
            process_job_single(
                clip_sources[0],
                output_path,
                work_dir,
                prefs,
                tw,
                th,
                music_track,
            )
        else:
            process_job_merge(
                clip_sources,
                output_path,
                work_dir,
                prefs,
                tw,
                th,
                music_track,
            )
        posts: list[PostResult] = []
        if rec.post_targets:
            title = (rec.caption or "Flooring reel")[:100]
            posts = publish_all(
                rec.post_targets,
                rec.caption or "",
                output_path,
                title=title,
            )
        update_job(
            job_id,
            status=JobStatus.done,
            output_path=output_path,
            work_dir=work_dir,
            post_results=posts,
        )
    except Exception as e:
        update_job(job_id, status=JobStatus.error, error=str(e))
    finally:
        rec2 = get_job(job_id)
        if rec2:
            for p in rec2.upload_paths:
                if p.exists():
                    try:
                        p.unlink()
                    except Exception:
                        pass


def _job_status_payload(rec) -> JobStatusResponse:
    jid = rec.id
    download = None
    out_preview = None
    if rec.status == JobStatus.done and rec.output_path and rec.output_path.exists():
        download = f"/api/jobs/{jid}/file"
        out_preview = f"/api/jobs/{jid}/preview/output"
    src_urls: list[str] = []
    if rec.source_paths:
        for i in range(len(rec.source_paths)):
            p = rec.source_paths[i]
            if p.is_file():
                src_urls.append(f"/api/jobs/{jid}/preview/source/{i}")
    reprocess_ready = bool(rec.source_paths and all(p.is_file() for p in rec.source_paths))
    return JobStatusResponse(
        id=rec.id,
        status=rec.status,
        error=rec.error,
        download_url=download,
        posts=rec.post_results or [],
        output_preview_url=out_preview,
        source_preview_urls=src_urls,
        reprocess_ready=reprocess_ready,
        target_w=rec.target_w,
        target_h=rec.target_h,
    )


@router.post("", response_model=JobCreateResponse)
async def create_upload_job(
    files: Annotated[list[UploadFile], File()],
    caption: str = Form(""),
    post_to: str = Form(""),
    instructions: str = Form(""),
    aspect: str = Form("9:16"),
    target_width: str = Form(""),
    target_height: str = Form(""),
    music_mode: str = Form("random"),
    music_library_file: str = Form(""),
    music_file: Annotated[UploadFile | None, File()] = None,
):
    if not files:
        raise HTTPException(400, "Add at least one video file")
    if len(files) > MAX_FILES:
        raise HTTPException(400, f"Too many files (max {MAX_FILES})")
    if len(instructions) > MAX_INSTRUCTIONS_LEN:
        raise HTTPException(400, f"Instructions too long (max {MAX_INSTRUCTIONS_LEN} characters)")

    tw_s, th_s = target_width.strip(), target_height.strip()
    tw = int(tw_s) if tw_s.isdigit() else None
    th = int(th_s) if th_s.isdigit() else None
    tw, th, preset_key = _parse_target_size(aspect, tw, th)

    mm = _music_mode(music_mode)
    lib_name = (music_library_file or "").strip() or None
    if mm == "library" and not lib_name:
        raise HTTPException(400, "Pick a library track or choose Random / Upload / No music.")

    custom_music: Path | None = None
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    jid = str(uuid4())

    if mm == "upload" and music_file and music_file.filename:
        suf = Path(music_file.filename).suffix.lower()
        if suf not in ALLOWED_MUSIC:
            raise HTTPException(400, "Music file must be .mp3, .wav, or .m4a")
        raw = music_file.file.read()
        if len(raw) > MAX_MUSIC_UPLOAD_MB * 1024 * 1024:
            raise HTTPException(400, f"Music file too large (max {MAX_MUSIC_UPLOAD_MB} MB)")
        custom_music = UPLOAD_DIR / f"{jid}_music{suf}"
        custom_music.write_bytes(raw)

    if mm == "upload" and not custom_music:
        raise HTTPException(
            400,
            "Upload a music file (.mp3 / .wav / .m4a) when using “Upload my own”.",
        )

    saved: list[Path] = []
    for i, file in enumerate(files):
        if not file.filename:
            raise HTTPException(400, f"File #{i + 1} has no name")
        suf = Path(file.filename).suffix.lower()
        if suf not in ALLOWED_EXT:
            raise HTTPException(
                400,
                f"Unsupported type for {file.filename}; use mp4, mov, webm, or mkv",
            )
        raw = file.file.read()
        if len(raw) > MAX_UPLOAD_MB * 1024 * 1024:
            raise HTTPException(400, f"{file.filename} exceeds max {MAX_UPLOAD_MB} MB")
        dest = UPLOAD_DIR / f"{jid}_p{i}{suf}"
        dest.write_bytes(raw)
        saved.append(dest)

    targets: list[str] = []
    if post_to.strip():
        if post_to.strip().startswith("["):
            try:
                targets = json.loads(post_to)
            except json.JSONDecodeError:
                targets = []
        else:
            targets = [x.strip() for x in post_to.split(",") if x.strip()]
    targets = parse_post_targets(targets)

    rec = register_job(
        jid,
        saved,
        caption=caption,
        post_targets=targets,
        instructions=instructions.strip(),
        target_w=tw,
        target_h=th,
        aspect_preset=preset_key,
        music_mode=mm,
        music_library_name=lib_name,
        custom_music_upload=custom_music,
    )
    _executor.submit(_run_pipeline, rec.id)
    return JobCreateResponse(id=rec.id, status=JobStatus.pending)


@router.post("/{job_id}/reprocess", response_model=JobCreateResponse)
async def reprocess_job(
    job_id: str,
    instructions: str = Form(""),
    aspect: str = Form("9:16"),
    target_width: str = Form(""),
    target_height: str = Form(""),
    music_mode: str = Form("random"),
    music_library_file: str = Form(""),
    music_file: Annotated[UploadFile | None, File()] = None,
):
    rec = get_job(job_id)
    if not rec or not rec.source_paths or not all(p.is_file() for p in rec.source_paths):
        raise HTTPException(
            404,
            "Job not found or originals are no longer on disk. Upload a new project.",
        )

    tw_s, th_s = target_width.strip(), target_height.strip()
    tw = int(tw_s) if tw_s.isdigit() else None
    th = int(th_s) if th_s.isdigit() else None
    tw, th, asp = _parse_target_size(aspect, tw, th)
    mm = _music_mode(music_mode)
    lib_name = (music_library_file or "").strip() or None
    if mm == "library" and not lib_name:
        raise HTTPException(400, "Pick a library track or choose Random / Upload / No music.")

    custom_music = None if mm == "none" else rec.custom_music_upload
    if mm == "upload" and music_file and music_file.filename:
        suf = Path(music_file.filename).suffix.lower()
        if suf not in ALLOWED_MUSIC:
            raise HTTPException(400, "Music file must be .mp3, .wav, or .m4a")
        raw = music_file.file.read()
        if len(raw) > MAX_MUSIC_UPLOAD_MB * 1024 * 1024:
            raise HTTPException(400, f"Music file too large (max {MAX_MUSIC_UPLOAD_MB} MB)")
        dest = UPLOAD_DIR / f"{job_id}_re_music{suf}"
        dest.write_bytes(raw)
        custom_music = dest

    if mm == "upload" and not custom_music:
        raise HTTPException(
            400,
            "Upload a music file or switch to Random / Library / No music. "
            "No custom track is saved for this job yet.",
        )

    update_job(
        job_id,
        instructions=instructions.strip(),
        target_w=tw,
        target_h=th,
        aspect_preset=asp,
        music_mode=mm,
        music_library_name=lib_name,
        custom_music_upload=custom_music,
        status=JobStatus.pending,
        error=None,
        post_results=[],
    )
    _executor.submit(_run_pipeline, job_id)
    return JobCreateResponse(id=job_id, status=JobStatus.pending)


@router.get("/{job_id}", response_model=JobStatusResponse)
def job_status(job_id: str):
    rec = get_job(job_id)
    if not rec:
        raise HTTPException(404, "Job not found")
    return _job_status_payload(rec)


@router.get("/{job_id}/preview/output")
def preview_output(job_id: str):
    rec = get_job(job_id)
    if not rec or not rec.output_path or not rec.output_path.is_file():
        raise HTTPException(404, "Output not available")
    return FileResponse(
        path=rec.output_path,
        media_type="video/mp4",
        filename="preview.mp4",
        content_disposition_type="inline",
    )


@router.get("/{job_id}/preview/source/{idx:int}")
def preview_source(job_id: str, idx: int):
    rec = get_job(job_id)
    if not rec or idx < 0 or idx >= len(rec.source_paths):
        raise HTTPException(404, "Source not found")
    path = rec.source_paths[idx]
    if not path.is_file():
        raise HTTPException(404, "Source file missing")
    media = "video/mp4" if path.suffix.lower() == ".mp4" else "video/quicktime"
    if path.suffix.lower() == ".webm":
        media = "video/webm"
    return FileResponse(
        path=path,
        media_type=media,
        filename=f"original_{idx}{path.suffix}",
        content_disposition_type="inline",
    )


@router.get("/{job_id}/file")
def job_file(job_id: str):
    rec = get_job(job_id)
    if not rec or rec.status != JobStatus.done or not rec.output_path or not rec.output_path.exists():
        raise HTTPException(404, "File not ready")
    return FileResponse(
        path=rec.output_path,
        media_type="video/mp4",
        filename=f"flooring-edit-{job_id}.mp4",
    )
