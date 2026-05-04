import base64
import hashlib
import secrets
import time
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse, RedirectResponse

from app.config import (
    GOOGLE_CLIENT_ID,
    LINKEDIN_CLIENT_ID,
    META_APP_ID,
    PUBLIC_BASE_URL,
    TIKTOK_CLIENT_KEY,
    X_CLIENT_ID,
)
from app.social import google_youtube, linkedin as li
from app.social import meta_instagram as meta
from app.social import tiktok as tk
from app.social import twitter_x as tx
from app.social.state import sign_state, verify_state
from app.social.store import delete_tokens, list_connected_platforms, save_tokens

router = APIRouter(prefix="/api/social", tags=["social"])


def _redirect_error(msg: str) -> RedirectResponse:
    from urllib.parse import quote

    return RedirectResponse(url=f"/?oauth_error={quote(msg[:200])}", status_code=302)


def _oauth_callback_url(platform: str) -> str:
    """Exact redirect URI to register in each platform’s developer console."""
    return f"{PUBLIC_BASE_URL}/api/social/{platform}/callback"


@router.get("/status")
def social_status():
    known = ["youtube", "tiktok", "instagram", "linkedin", "twitter"]
    connected = {x["platform"] for x in list_connected_platforms()}
    return {
        "public_base_url": PUBLIC_BASE_URL,
        "oauth_redirects": {p: _oauth_callback_url(p) for p in known},
        "accounts": [
            {
                "platform": p,
                "connected": p in connected,
                "configured": _is_configured(p),
            }
            for p in known
        ],
    }


def _is_configured(platform: str) -> bool:
    if platform == "youtube":
        return bool(GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET)
    if platform == "tiktok":
        return bool(TIKTOK_CLIENT_KEY and TIKTOK_CLIENT_SECRET)
    if platform == "instagram":
        return bool(META_APP_ID and META_APP_SECRET)
    if platform == "linkedin":
        return bool(LINKEDIN_CLIENT_ID and LINKEDIN_CLIENT_SECRET)
    if platform == "twitter":
        return bool(X_CLIENT_ID and X_CLIENT_SECRET)
    return False


@router.get("/{platform}/authorize")
def authorize(platform: str):
    if not _is_configured(platform):
        raise HTTPException(400, f"{platform} is not configured (missing client env vars)")
    ts = time.time()
    if platform == "youtube":
        st = sign_state({"ts": ts, "platform": "youtube"})
        url = google_youtube.authorize_url(st)
        return RedirectResponse(url, status_code=302)
    if platform == "tiktok":
        verifier = secrets.token_urlsafe(48)[:64]
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        st = sign_state({"ts": ts, "platform": "tiktok", "pv": verifier})
        url = tk.authorize_url(st, challenge)
        return RedirectResponse(url, status_code=302)
    if platform == "instagram":
        st = sign_state({"ts": ts, "platform": "instagram"})
        url = meta.authorize_url(st)
        return RedirectResponse(url, status_code=302)
    if platform == "linkedin":
        st = sign_state({"ts": ts, "platform": "linkedin"})
        url = li.authorize_url(st)
        return RedirectResponse(url, status_code=302)
    if platform == "twitter":
        verifier, challenge = tx.make_pkce_pair()
        st = sign_state({"ts": ts, "platform": "twitter", "pv": verifier})
        url = tx.authorize_url(st, challenge)
        return RedirectResponse(url, status_code=302)
    raise HTTPException(404, "Unknown platform")


@router.get("/{platform}/callback")
def oauth_callback(
    platform: str,
    code: Annotated[str | None, Query()] = None,
    state: Annotated[str | None, Query()] = None,
    error: Annotated[str | None, Query()] = None,
    error_description: Annotated[str | None, Query()] = None,
):
    if error:
        return _redirect_error(error_description or error)
    if not code or not state:
        return _redirect_error("missing code or state")
    data = verify_state(state)
    if not data or data.get("platform") != platform:
        return _redirect_error("invalid state")

    try:
        if platform == "youtube":
            tok = google_youtube.exchange_code(code)
            exp = time.time() + int(tok.get("expires_in", 3600))
            save_tokens(
                "youtube",
                tok["access_token"],
                tok.get("refresh_token"),
                exp,
                account_label="YouTube",
                meta={},
            )
        elif platform == "tiktok":
            pv = data.get("pv") or ""
            tok = tk.exchange_code(code, pv)
            body = tok.get("data") if isinstance(tok.get("data"), dict) else tok
            access = body.get("access_token") or tok.get("access_token")
            refresh = body.get("refresh_token") or tok.get("refresh_token")
            exp_in = body.get("expires_in") or tok.get("expires_in") or 86400
            exp = time.time() + int(exp_in)
            if not access:
                raise ValueError("TikTok token response missing access_token")
            save_tokens("tiktok", access, refresh, exp, account_label="TikTok", meta={})
        elif platform == "instagram":
            tok = meta.exchange_code(code)
            access = tok["access_token"]
            exp_in = int(tok.get("expires_in", 3600))
            try:
                ll = meta.long_lived(access)
                access = ll["access_token"]
                exp_in = int(ll.get("expires_in", exp_in))
            except Exception:
                pass
            exp = time.time() + exp_in
            save_tokens("instagram", access, None, exp, account_label="Instagram", meta={})
        elif platform == "linkedin":
            tok = li.exchange_code(code)
            exp = time.time() + int(tok.get("expires_in", 3600))
            save_tokens(
                "linkedin",
                tok["access_token"],
                tok.get("refresh_token"),
                exp,
                account_label="LinkedIn",
                meta={},
            )
        elif platform == "twitter":
            pv = data.get("pv") or ""
            tok = tx.exchange_code(code, pv)
            exp = time.time() + int(tok.get("expires_in", 3600))
            save_tokens(
                "twitter",
                tok["access_token"],
                tok.get("refresh_token"),
                exp,
                account_label="X",
                meta={},
            )
        else:
            return _redirect_error("unknown platform")
    except Exception as e:
        return _redirect_error(str(e))

    return RedirectResponse(url=f"/?connected={platform}", status_code=302)


@router.post("/{platform}/disconnect")
def disconnect(platform: str):
    delete_tokens(platform)
    return {"ok": True}
