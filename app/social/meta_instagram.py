"""Meta (Facebook Login) OAuth — Instagram Graph publishing needs IG user id + permissions."""

import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx

from app.config import META_APP_ID, META_APP_SECRET, PUBLIC_BASE_URL

AUTH = "https://www.facebook.com/v21.0/dialog/oauth"
TOKEN = "https://graph.facebook.com/v21.0/oauth/access_token"


def authorize_url(state: str) -> str:
    redirect = f"{PUBLIC_BASE_URL}/api/social/instagram/callback"
    params = {
        "client_id": META_APP_ID,
        "redirect_uri": redirect,
        "state": state,
        "response_type": "code",
        "scope": "instagram_basic,instagram_content_publish,pages_show_list",
    }
    return f"{AUTH}?{urlencode(params)}"


def exchange_code(code: str) -> dict[str, Any]:
    redirect = f"{PUBLIC_BASE_URL}/api/social/instagram/callback"
    with httpx.Client(timeout=60.0) as client:
        r = client.get(
            TOKEN,
            params={
                "client_id": META_APP_ID,
                "redirect_uri": redirect,
                "client_secret": META_APP_SECRET,
                "code": code,
            },
        )
        r.raise_for_status()
        return r.json()


def long_lived(short_token: str) -> dict[str, Any]:
    with httpx.Client(timeout=60.0) as client:
        r = client.get(
            "https://graph.facebook.com/v21.0/oauth/access_token",
            params={
                "grant_type": "fb_exchange_token",
                "client_id": META_APP_ID,
                "client_secret": META_APP_SECRET,
                "fb_exchange_token": short_token,
            },
        )
        r.raise_for_status()
        return r.json()


def post_reel_placeholder(_access_token: str, _ig_user_id: str, _video_path: Path, _caption: str) -> str:
    raise NotImplementedError(
        "Set INSTAGRAM_USER_ID and implement reels publish (container + publish) via Graph API."
    )


def token_needs_refresh(expires_at: float | None) -> bool:
    if expires_at is None:
        return False
    return time.time() > expires_at - 120
