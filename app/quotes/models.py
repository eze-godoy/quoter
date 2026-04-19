from datetime import datetime

from sqlalchemy import Index, UniqueConstraint
from sqlmodel import Field, SQLModel


class Quote(SQLModel, table=True):
    __tablename__ = "quotes"
    __table_args__ = (
        UniqueConstraint("user_id", "book_id", "content_hash"),
        Index("idx_quotes_user", "user_id"),
        Index("idx_quotes_user_book", "user_id", "book_id"),
        Index("idx_quotes_user_created", "user_id", "created_at"),
        Index("idx_quotes_user_score", "user_id", "score"),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id")
    book_id: int = Field(foreign_key="books.id")
    chapter_id: int | None = Field(default=None, foreign_key="chapters.id")
    chapter_text: str | None = None
    text: str
    note: str | None = None
    location: str | None = None
    color: str | None = None
    highlighted_at: datetime | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    content_hash: str
    source: str | None = None
    score: float = Field(default=1.0)
    shown_count: int = Field(default=0)
    last_shown_at: datetime | None = None
    deleted_at: datetime | None = None


class Tag(SQLModel, table=True):
    __tablename__ = "tags"
    __table_args__ = (UniqueConstraint("user_id", "name"),)

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id")
    name: str
    color: str | None = None


class QuoteTag(SQLModel, table=True):
    __tablename__ = "quote_tags"

    quote_id: int = Field(foreign_key="quotes.id", primary_key=True)
    tag_id: int = Field(foreign_key="tags.id", primary_key=True)
