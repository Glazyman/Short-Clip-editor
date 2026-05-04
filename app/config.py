import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
# Load `.env` then `env.local` (local overrides; `env.local` is gitignored).
load_dotenv(BASE_DIR / ".env")
load_dotenv(BASE_DIR / "env.local", override=True)
DATA_DIR = Path(os.environ.get("DATA_DIR", str(BASE_DIR / "data")))
UPLOAD_DIR = DATA_DIR / "uploads"
OUTPUT_DIR = DATA_DIR / "outputs"
MUSIC_DIR = Path(os.environ.get("MUSIC_DIR", str(BASE_DIR / "music")))
DB_PATH = DATA_DIR / "app.db"

TARGET_W = int(os.environ.get("TARGET_W", "1080"))
TARGET_H = int(os.environ.get("TARGET_H", "1920"))

SILENCE_NOISE_DB = float(os.environ.get("SILENCE_NOISE_DB", "-30"))
SILENCE_MIN_DURATION = float(os.environ.get("SILENCE_MIN_DURATION", "0.5"))
MIN_KEEP_SEGMENT = float(os.environ.get("MIN_KEEP_SEGMENT", "0.2"))

MUSIC_VOLUME = float(os.environ.get("MUSIC_VOLUME", "0.12"))

MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "500"))

# OAuth / social (optional)
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
TOKEN_ENCRYPTION_KEY = os.environ.get("TOKEN_ENCRYPTION_KEY", "")  # Fernet key base64; empty = store plaintext (dev only)
SESSION_SECRET = os.environ.get("SESSION_SECRET", "change-me-in-production-use-openssl-rand")

GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")
TIKTOK_CLIENT_KEY = os.environ.get("TIKTOK_CLIENT_KEY", "")
TIKTOK_CLIENT_SECRET = os.environ.get("TIKTOK_CLIENT_SECRET", "")
META_APP_ID = os.environ.get("META_APP_ID", "")
META_APP_SECRET = os.environ.get("META_APP_SECRET", "")
LINKEDIN_CLIENT_ID = os.environ.get("LINKEDIN_CLIENT_ID", "")
LINKEDIN_CLIENT_SECRET = os.environ.get("LINKEDIN_CLIENT_SECRET", "")
X_CLIENT_ID = os.environ.get("X_CLIENT_ID", "")
X_CLIENT_SECRET = os.environ.get("X_CLIENT_SECRET", "")
