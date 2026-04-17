from datetime import datetime

from sqlalchemy import Index, UniqueConstraint
from sqlmodel import Field, SQLModel


class ReadingList(SQLModel, table=True):
    __tablename__ = "reading_list"
    __table_args__ = (
        UniqueConstraint("user_id", "book_id"),
        Index("idx_reading_list_user_status", "user_id", "status"),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id")
    book_id: int = Field(foreign_key="books.id")
    status: str = Field(default="want")
    priority: int = Field(default=0)
    added_at: datetime = Field(default_factory=datetime.utcnow)
