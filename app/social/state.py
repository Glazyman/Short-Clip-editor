import base64
import hashlib
import hmac
import json
import time

from app.config import SESSION_SECRET


def sign_state(payload: dict) -> str:
    body = json.dumps(payload, separators=(",", ":")).encode()
    sig = hmac.new(SESSION_SECRET.encode(), body, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(body).decode().rstrip("=") + "." + base64.urlsafe_b64encode(sig).decode().rstrip("=")


def verify_state(token: str, max_age_sec: int = 600) -> dict | None:
    try:
        body_b64, sig_b64 = token.split(".")
        pad = lambda s: s + "=" * (-len(s) % 4)
        body = base64.urlsafe_b64decode(pad(body_b64))
        sig = base64.urlsafe_b64decode(pad(sig_b64))
        expect = hmac.new(SESSION_SECRET.encode(), body, hashlib.sha256).digest()
        if not hmac.compare_digest(sig, expect):
            return None
        data = json.loads(body.decode())
        if time.time() - float(data.get("ts", 0)) > max_age_sec:
            return None
        return data
    except Exception:
        return None
