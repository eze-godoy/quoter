from datetime import datetime

from sqlalchemy import Index
from sqlmodel import Field, SQLModel


class Feedback(SQLModel, table=True):
    __tablename__ = "feedback"
    __table_args__ = (Index("idx_feedback_user_quote", "user_id", "quote_id"),)

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id")
    quote_id: int = Field(foreign_key="quotes.id")
    score: int
    shown_at: datetime = Field(default_factory=datetime.utcnow)
    context: str | None = None
