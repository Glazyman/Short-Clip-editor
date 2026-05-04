"""Publish finished video to connected platforms."""

import time
from pathlib import Path

from app.models import PostResult
from app.social import google_youtube
from app.social.store import load_tokens, save_tokens


def _youtube_ensure_token(row: dict) -> str:
    exp = row.get("expires_at")
    refresh = row.get("refresh_token")
    access = row["access_token"]
    if exp and time.time() < float(exp) - 60:
        return access
    if not refresh:
        return access
    data = google_youtube.refresh_access(refresh)
    new_access = data["access_token"]
    new_exp = time.time() + int(data.get("expires_in", 3600))
    new_refresh = data.get("refresh_token") or refresh
    save_tokens(
        "youtube",
        new_access,
        new_refresh,
        new_exp,
        account_label=row.get("account_label"),
        meta=row.get("meta") or {},
    )
    return new_access


def publish_all(
    targets: list[str],
    caption: str,
    video_path: Path,
    title: str | None = None,
) -> list[PostResult]:
    """Sync publish for each target; failures are non-fatal."""
    out: list[PostResult] = []
    path = Path(video_path)
    if not path.is_file():
        return [PostResult(platform="all", status="error", detail="Output file missing")]

    ttitle = title or path.stem

    for platform in targets:
        if platform == "youtube":
            row = load_tokens("youtube")
            if not row:
                out.append(PostResult(platform=platform, status="skipped", detail="Not connected"))
                continue
            try:
                token = _youtube_ensure_token(row)
                vid = google_youtube.upload_video(token, path, ttitle, caption)
                out.append(PostResult(platform=platform, status="ok", detail=f"video_id={vid}"))
            except Exception as e:
                out.append(PostResult(platform=platform, status="error", detail=str(e)[:500]))
            continue

        row = load_tokens(platform)
        if not row:
            out.append(PostResult(platform=platform, status="skipped", detail="Not connected"))
            continue

        try:
            if platform == "tiktok":
                from app.social import tiktok as tik

                tik.post_video_placeholder(row["access_token"], path, caption)
            elif platform == "instagram":
                from app.social import meta_instagram as meta

                meta.post_reel_placeholder(row["access_token"], "", path, caption)
            elif platform == "linkedin":
                from app.social import linkedin as li

                li.post_video_placeholder(row["access_token"], path, caption)
            elif platform == "twitter":
                from app.social import twitter_x as tx

                tx.post_video_placeholder(row["access_token"], path, caption)
            else:
                out.append(PostResult(platform=platform, status="skipped", detail="Unknown platform"))
                continue
        except NotImplementedError as e:
            out.append(PostResult(platform=platform, status="error", detail=str(e)[:500]))
        except Exception as e:
            out.append(PostResult(platform=platform, status="error", detail=str(e)[:500]))

    return out
