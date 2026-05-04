"""X (Twitter) OAuth 2.0 with PKCE — posting often requires a paid X developer plan."""

import base64
import hashlib
import secrets
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx

from app.config import PUBLIC_BASE_URL, X_CLIENT_ID, X_CLIENT_SECRET

AUTH = "https://twitter.com/i/oauth2/authorize"
TOKEN = "https://api.twitter.com/2/oauth2/token"


def _basic_auth() -> str:
    raw = f"{X_CLIENT_ID}:{X_CLIENT_SECRET}".encode()
    return base64.b64encode(raw).decode()


def authorize_url(state: str, code_challenge: str) -> str:
    redirect = f"{PUBLIC_BASE_URL}/api/social/twitter/callback"
    params = {
        "response_type": "code",
        "client_id": X_CLIENT_ID,
        "redirect_uri": redirect,
        "scope": "tweet.read tweet.write users.read offline.access media.write",
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    return f"{AUTH}?{urlencode(params)}"


def make_pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)[:128]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    return verifier, challenge


def exchange_code(code: str, code_verifier: str) -> dict[str, Any]:
    redirect = f"{PUBLIC_BASE_URL}/api/social/twitter/callback"
    data = {
        "code": code,
        "grant_type": "authorization_code",
        "client_id": X_CLIENT_ID,
        "redirect_uri": redirect,
        "code_verifier": code_verifier,
    }
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Authorization": f"Basic {_basic_auth()}",
    }
    with httpx.Client(timeout=60.0) as client:
        r = client.post(TOKEN, data=data, headers=headers)
        r.raise_for_status()
        return r.json()


def post_video_placeholder(_access_token: str, _video_path: Path, _caption: str) -> str:
    raise NotImplementedError(
        "X API v2 media upload + tweet creation may require a paid developer tier; implement when available."
    )


def token_needs_refresh(expires_at: float | None) -> bool:
    if expires_at is None:
        return False
    return time.time() > expires_at - 120
