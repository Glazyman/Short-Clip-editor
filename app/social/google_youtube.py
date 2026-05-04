"""Google OAuth + YouTube Data API resumable upload."""

from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx

from app.config import GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, PUBLIC_BASE_URL


GOOGLE_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
YOUTUBE_UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos"
SCOPES = "https://www.googleapis.com/auth/youtube.upload"


def authorize_url(state: str) -> str:
    redirect = f"{PUBLIC_BASE_URL}/api/social/youtube/callback"
    params = {
        "client_id": GOOGLE_CLIENT_ID,
        "redirect_uri": redirect,
        "response_type": "code",
        "scope": SCOPES,
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }
    return f"{GOOGLE_AUTH}?{urlencode(params)}"


def exchange_code(code: str) -> dict[str, Any]:
    redirect = f"{PUBLIC_BASE_URL}/api/social/youtube/callback"
    data = {
        "code": code,
        "client_id": GOOGLE_CLIENT_ID,
        "client_secret": GOOGLE_CLIENT_SECRET,
        "redirect_uri": redirect,
        "grant_type": "authorization_code",
    }
    with httpx.Client(timeout=60.0) as client:
        r = client.post(GOOGLE_TOKEN, data=data)
        r.raise_for_status()
        return r.json()


def refresh_access(refresh_token: str) -> dict[str, Any]:
    data = {
        "client_id": GOOGLE_CLIENT_ID,
        "client_secret": GOOGLE_CLIENT_SECRET,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }
    with httpx.Client(timeout=60.0) as client:
        r = client.post(GOOGLE_TOKEN, data=data)
        r.raise_for_status()
        return r.json()


def upload_video(access_token: str, video_path: Path, title: str, description: str = "") -> str:
    """Resumable upload; returns video id."""
    path = Path(video_path)
    size = path.stat().st_size
    headers = {
        "Authorization": f"Bearer {access_token}",
        "X-Upload-Content-Length": str(size),
        "X-Upload-Content-Type": "video/mp4",
    }
    meta = {
        "snippet": {"title": title[:100], "description": description[:5000], "categoryId": "22"},
        "status": {"privacyStatus": "public"},
    }
    init_url = f"{YOUTUBE_UPLOAD}?uploadType=resumable&part=snippet,status"
    with httpx.Client(timeout=300.0) as client:
        r = client.post(init_url, headers=headers, json=meta)
        r.raise_for_status()
        session_url = r.headers.get("Location")
        if not session_url:
            raise RuntimeError("YouTube resumable: no Location header")
        body = path.read_bytes()
        up = client.put(session_url, content=body, headers={"Content-Type": "video/mp4"})
        up.raise_for_status()
        data = up.json()
        return str(data.get("id", ""))
