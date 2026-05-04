CREATE TABLE IF NOT EXISTS oauth_accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    platform TEXT NOT NULL,
    account_label TEXT,
    access_token_enc BLOB NOT NULL,
    refresh_token_enc BLOB,
    expires_at REAL,
    meta_json TEXT,
    UNIQUE(platform)
);
