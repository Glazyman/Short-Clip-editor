import json
import sqlite3
from typing import Any

from app.db.session import get_db
from app.social.crypto_tokens import decrypt_blob, encrypt_blob


def save_tokens(
    platform: str,
    access_token: str,
    refresh_token: str | None,
    expires_at: float | None,
    account_label: str | None = None,
    meta: dict[str, Any] | None = None,
) -> None:
    meta_json = json.dumps(meta or {})
    refresh_enc = encrypt_blob(refresh_token) if refresh_token else None
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO oauth_accounts (platform, account_label, access_token_enc, refresh_token_enc, expires_at, meta_json)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(platform) DO UPDATE SET
              account_label=excluded.account_label,
              access_token_enc=excluded.access_token_enc,
              refresh_token_enc=excluded.refresh_token_enc,
              expires_at=excluded.expires_at,
              meta_json=excluded.meta_json
            """,
            (
                platform,
                account_label,
                encrypt_blob(access_token),
                refresh_enc,
                expires_at,
                meta_json,
            ),
        )
        conn.commit()


def delete_tokens(platform: str) -> None:
    with get_db() as conn:
        conn.execute("DELETE FROM oauth_accounts WHERE platform = ?", (platform,))
        conn.commit()


def load_tokens(platform: str) -> dict[str, Any] | None:
    with get_db() as conn:
        row = conn.execute(
            "SELECT platform, account_label, access_token_enc, refresh_token_enc, expires_at, meta_json FROM oauth_accounts WHERE platform = ?",
            (platform,),
        ).fetchone()
    if not row:
        return None
    refresh_raw = row["refresh_token_enc"]
    rt = decrypt_blob(refresh_raw) if refresh_raw else None
    if rt == "":
        rt = None
    return {
        "platform": row["platform"],
        "account_label": row["account_label"],
        "access_token": decrypt_blob(row["access_token_enc"]),
        "refresh_token": rt,
        "expires_at": row["expires_at"],
        "meta": json.loads(row["meta_json"] or "{}"),
    }


def list_connected_platforms() -> list[dict[str, Any]]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT platform, account_label FROM oauth_accounts"
        ).fetchall()
    return [{"platform": r["platform"], "label": r["account_label"], "connected": True} for r in rows]
