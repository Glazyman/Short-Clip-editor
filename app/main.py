from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.config import BASE_DIR, MUSIC_DIR, OUTPUT_DIR, UPLOAD_DIR
from app.db.session import init_db
from app.routers import jobs, music, social


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    for d in (UPLOAD_DIR, OUTPUT_DIR, MUSIC_DIR, UPLOAD_DIR.parent):
        Path(d).mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(title="Flooring video auto-editor", lifespan=lifespan)
app.include_router(jobs.router)
app.include_router(music.router)
app.include_router(social.router)

static_dir = BASE_DIR / "static"
if static_dir.is_dir():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.get("/")
def index():
    index_path = static_dir / "index.html"
    if index_path.is_file():
        return FileResponse(index_path)
    return HTMLResponse("<p>Missing static/index.html</p>", status_code=500)


@app.get("/connect")
def connect_page():
    """Direct OAuth login links (same flow as “Connect account” on the home page)."""
    path = static_dir / "connect.html"
    if path.is_file():
        return FileResponse(path)
    return HTMLResponse("<p>Missing static/connect.html</p>", status_code=500)
