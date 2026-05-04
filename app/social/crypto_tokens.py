"""Optional Fernet encryption for tokens at rest."""

import base64
import os

from app.config import TOKEN_ENCRYPTION_KEY

try:
    from cryptography.fernet import Fernet, InvalidToken
except ImportError:  # pragma: no cover
    Fernet = None  # type: ignore
    InvalidToken = Exception  # type: ignore


def _fernet() -> "Fernet | None":
    if not TOKEN_ENCRYPTION_KEY or Fernet is None:
        return None
    key = TOKEN_ENCRYPTION_KEY.strip().encode()
    try:
        return Fernet(key)
    except Exception:
        return None


def encrypt_blob(data: str) -> bytes:
    f = _fernet()
    if f is None:
        return data.encode("utf-8")
    return f.encrypt(data.encode("utf-8"))


def decrypt_blob(blob: bytes) -> str:
    f = _fernet()
    if f is None:
        return blob.decode("utf-8")
    try:
        return f.decrypt(blob).decode("utf-8")
    except InvalidToken:
        return ""
