from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    pending = "pending"
    processing = "processing"
    done = "done"
    error = "error"


class PostPlatform(str, Enum):
    youtube = "youtube"
    tiktok = "tiktok"
    instagram = "instagram"
    linkedin = "linkedin"
    twitter = "twitter"


class JobCreateResponse(BaseModel):
    id: str
    status: JobStatus


class PostResult(BaseModel):
    platform: str
    status: str  # ok | error | skipped
    detail: str | None = None


class JobStatusResponse(BaseModel):
    id: str
    status: JobStatus
    error: str | None = None
    download_url: str | None = None
    posts: list[PostResult] = Field(default_factory=list)
    output_preview_url: str | None = None
    source_preview_urls: list[str] = Field(default_factory=list)
    reprocess_ready: bool = False
    target_w: int | None = None
    target_h: int | None = None


class SocialStatusItem(BaseModel):
    platform: str
    connected: bool
    label: str | None = None
