from datetime import datetime

from pydantic import BaseModel, ConfigDict


class QuoteCreate(BaseModel):
    book_id: int
    text: str
    note: str | None = None
    location: str | None = None
    chapter_text: str | None = None
    color: str | None = None
    highlighted_at: datetime | None = None
    source: str | None = None


class QuoteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    book_id: int
    chapter_id: int | None = None
    chapter_text: str | None = None
    text: str
    note: str | None = None
    location: str | None = None
    color: str | None = None
    highlighted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    content_hash: str
    source: str | None = None
    score: float
    shown_count: int
    last_shown_at: datetime | None = None
    deleted_at: datetime | None = None


class QuoteUpdate(BaseModel):
    text: str | None = None
    note: str | None = None
    location: str | None = None
    chapter_text: str | None = None
    color: str | None = None
    highlighted_at: datetime | None = None
