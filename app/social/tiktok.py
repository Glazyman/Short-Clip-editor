"""TikTok OAuth (Login Kit) — token exchange; video init requires Content Posting API approval."""

import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx

from app.config import PUBLIC_BASE_URL, TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET

AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"


def authorize_url(state: str, code_challenge: str) -> str:
    redirect = f"{PUBLIC_BASE_URL}/api/social/tiktok/callback"
    params = {
        "client_key": TIKTOK_CLIENT_KEY,
        "scope": "user.info.basic,video.upload,video.publish",
        "response_type": "code",
        "redirect_uri": redirect,
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    return f"{AUTH_URL}?{urlencode(params)}"


def exchange_code(code: str, code_verifier: str) -> dict[str, Any]:
    redirect = f"{PUBLIC_BASE_URL}/api/social/tiktok/callback"
    payload = {
        "client_key": TIKTOK_CLIENT_KEY,
        "client_secret": TIKTOK_CLIENT_SECRET,
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": redirect,
        "code_verifier": code_verifier,
    }
    with httpx.Client(timeout=60.0) as client:
        r = client.post(
            TOKEN_URL,
            json=payload,
            headers={"Content-Type": "application/json"},
        )
        r.raise_for_status()
        return r.json()


def post_video_placeholder(_access_token: str, _video_path: Path, _caption: str) -> str:
    """TikTok direct-from-file server upload requires creator authorization + correct product setup."""
    raise NotImplementedError(
        "TikTok server-side upload: complete pull_from_url or file upload flow in TikTok Developer Portal."
    )


def token_needs_refresh(expires_at: float | None) -> bool:
    if expires_at is None:
        return False
    return time.time() > expires_at - 120
