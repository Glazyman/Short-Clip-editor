"""LinkedIn OAuth 2.0 — UGC video posting requires Marketing API / app review for many tenants."""

import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx

from app.config import LINKEDIN_CLIENT_ID, LINKEDIN_CLIENT_SECRET, PUBLIC_BASE_URL

AUTH = "https://www.linkedin.com/oauth/v2/authorization"
TOKEN = "https://www.linkedin.com/oauth/v2/accessToken"


def authorize_url(state: str) -> str:
    redirect = f"{PUBLIC_BASE_URL}/api/social/linkedin/callback"
    params = {
        "response_type": "code",
        "client_id": LINKEDIN_CLIENT_ID,
        "redirect_uri": redirect,
        "state": state,
        "scope": "openid profile w_member_social",
    }
    return f"{AUTH}?{urlencode(params)}"


def exchange_code(code: str) -> dict[str, Any]:
    redirect = f"{PUBLIC_BASE_URL}/api/social/linkedin/callback"
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect,
        "client_id": LINKEDIN_CLIENT_ID,
        "client_secret": LINKEDIN_CLIENT_SECRET,
    }
    with httpx.Client(timeout=60.0) as client:
        r = client.post(TOKEN, data=data, headers={"Content-Type": "application/x-www-form-urlencoded"})
        r.raise_for_status()
        return r.json()


def post_video_placeholder(_access_token: str, _video_path: Path, _caption: str) -> str:
    raise NotImplementedError(
        "LinkedIn video: implement registerUpload → upload binary → ugcPosts (author URN from /v2/userinfo)."
    )


def token_needs_refresh(expires_at: float | None) -> bool:
    if expires_at is None:
        return False
    return time.time() > expires_at - 120
