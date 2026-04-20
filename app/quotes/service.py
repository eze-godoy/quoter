import hashlib
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import func, select

from app.quotes.models import Quote
from app.quotes.schemas import QuoteCreate, QuoteUpdate


def make_content_hash(text: str, location: str | None = None) -> str:
    normalized = text.strip().lower()
    raw = f"{normalized}|{location or ''}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


async def create_quote(
    session: AsyncSession, data: QuoteCreate, user_id: int
) -> Quote:
    content_hash = make_content_hash(data.text, data.location)

    # Check for existing quote (dedup) — only among live quotes
    result = await session.execute(
        select(Quote).where(
            Quote.user_id == user_id,
            Quote.book_id == data.book_id,
            Quote.content_hash == content_hash,
            Quote.deleted_at.is_(None),
        )
    )
    existing = result.scalar_one_or_none()
    if existing:
        return existing

    quote = Quote(
        user_id=user_id,
        content_hash=content_hash,
        source=data.source or "manual",
        **data.model_dump(exclude_unset=True, exclude={"source"}),
    )
    session.add(quote)
    await session.commit()
    await session.refresh(quote)
    return quote


async def get_quote(session: AsyncSession, quote_id: int, user_id: int) -> Quote:
    quote = await session.get(Quote, quote_id)
    if not quote or quote.user_id != user_id or quote.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Quote not found")
    return quote


async def list_quotes(
    session: AsyncSession,
    user_id: int,
    book_id: int | None = None,
    q: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Quote]:
    stmt = select(Quote).where(Quote.user_id == user_id, Quote.deleted_at.is_(None))
    if book_id:
        stmt = stmt.where(Quote.book_id == book_id)
    if q:
        pattern = f"%{q}%"
        stmt = stmt.where(Quote.text.ilike(pattern) | Quote.note.ilike(pattern))
    stmt = stmt.order_by(Quote.created_at.desc()).offset(offset).limit(limit)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def update_quote(
    session: AsyncSession, quote_id: int, data: QuoteUpdate, user_id: int
) -> Quote:
    quote = await get_quote(session, quote_id, user_id)

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(quote, field, value)

    # Recompute hash if text or location changed
    if "text" in update_data or "location" in update_data:
        quote.content_hash = make_content_hash(quote.text, quote.location)

    quote.updated_at = datetime.utcnow()
    session.add(quote)
    await session.commit()
    await session.refresh(quote)
    return quote


async def delete_quote(
    session: AsyncSession, quote_id: int, user_id: int
) -> None:
    quote = await get_quote(session, quote_id, user_id)
    quote.deleted_at = datetime.utcnow()
    session.add(quote)
    await session.commit()


async def random_quote(
    session: AsyncSession,
    user_id: int,
    book_id: int | None = None,
    min_length: int | None = None,
    max_length: int | None = None,
) -> Quote | None:
    stmt = select(Quote).where(Quote.user_id == user_id, Quote.deleted_at.is_(None))
    if book_id:
        stmt = stmt.where(Quote.book_id == book_id)
    if min_length:
        stmt = stmt.where(func.length(Quote.text) >= min_length)
    if max_length:
        stmt = stmt.where(func.length(Quote.text) <= max_length)

    # Weight by score (higher score = more likely), deprioritize recently shown
    stmt = stmt.order_by(func.random()).limit(1)
    result = await session.execute(stmt)
    quote = result.scalar_one_or_none()

    if quote:
        quote.shown_count += 1
        quote.last_shown_at = datetime.utcnow()
        session.add(quote)
        await session.commit()
        await session.refresh(quote)

    return quote
