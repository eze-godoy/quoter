from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class BookCreate(BaseModel):
    isbn13: str | None = None
    isbn10: str | None = None
    title: str
    subtitle: str | None = None
    author: str
    published_year: int | None = None
    language: str = "en"
    page_count: int | None = None
    cover_url: str | None = None
    description: str | None = None


class BookRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    isbn13: str | None = None
    isbn10: str | None = None
    open_library_id: str | None = None
    google_books_id: str | None = None
    title: str
    subtitle: str | None = None
    author: str
    published_year: int | None = None
    language: str
    page_count: int | None = None
    cover_url: str | None = None
    description: str | None = None
    created_by: int | None = None
    created_at: datetime


class BookUpdate(BaseModel):
    title: str | None = None
    subtitle: str | None = None
    author: str | None = None
    isbn13: str | None = None
    isbn10: str | None = None
    published_year: int | None = None
    language: str | None = None
    page_count: int | None = None
    cover_url: str | None = None
    description: str | None = None


class UserBookRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    book_id: int
    rating: int | None = None
    date_added: datetime
    date_started: date | None = None
    date_finished: date | None = None
    notes: str | None = None
    source: str | None = None
