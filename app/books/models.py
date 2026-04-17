from datetime import date, datetime

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


class Book(SQLModel, table=True):
    __tablename__ = "books"

    id: int | None = Field(default=None, primary_key=True)
    isbn13: str | None = Field(default=None, unique=True)
    isbn10: str | None = None
    open_library_id: str | None = Field(default=None, unique=True)
    google_books_id: str | None = Field(default=None, unique=True)
    title: str
    subtitle: str | None = None
    author: str
    published_year: int | None = None
    language: str = Field(default="en")
    page_count: int | None = None
    cover_url: str | None = None
    description: str | None = None
    created_by: int | None = Field(default=None, foreign_key="users.id")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    title_author_key: str = Field(index=True)


class UserBook(SQLModel, table=True):
    __tablename__ = "user_books"
    __table_args__ = (UniqueConstraint("user_id", "book_id"),)

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    book_id: int = Field(foreign_key="books.id")
    rating: int | None = None
    date_added: datetime = Field(default_factory=datetime.utcnow)
    date_started: date | None = None
    date_finished: date | None = None
    notes: str | None = None
    source: str | None = None


class Chapter(SQLModel, table=True):
    __tablename__ = "chapters"
    __table_args__ = (UniqueConstraint("book_id", "number"),)

    id: int | None = Field(default=None, primary_key=True)
    book_id: int = Field(foreign_key="books.id")
    number: int | None = None
    title: str | None = None
