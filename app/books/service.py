import logging
import re

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.books.models import Book, UserBook
from app.books.schemas import BookCreate, BookUpdate

logger = logging.getLogger(__name__)


def make_title_author_key(title: str, author: str) -> str:
    raw = f"{title}{author}".lower()
    return re.sub(r"\s+", "", raw)


async def create_book(
    session: AsyncSession, data: BookCreate, user_id: int, auto_enrich: bool = True
) -> Book:
    key = make_title_author_key(data.title, data.author)

    # Check for existing book by ISBN or title_author_key
    existing = None
    if data.isbn13:
        result = await session.execute(select(Book).where(Book.isbn13 == data.isbn13))
        existing = result.scalar_one_or_none()
    if not existing:
        result = await session.execute(
            select(Book).where(Book.title_author_key == key)
        )
        existing = result.scalar_one_or_none()

    if existing:
        await _ensure_user_book(session, user_id, existing.id)
        await session.commit()
        return existing

    # Enrich from external APIs if ISBN provided
    book_data = data.model_dump(exclude_unset=True)
    if auto_enrich and data.isbn13:
        book_data = await _enrich_book_data(book_data, data.isbn13)

    # Recompute key in case enrichment changed title/author
    key = make_title_author_key(book_data.get("title", data.title), book_data.get("author", data.author))

    book = Book(**book_data, title_author_key=key, created_by=user_id)
    session.add(book)
    await session.flush()
    await _ensure_user_book(session, user_id, book.id)
    await session.commit()
    await session.refresh(book)
    return book


async def _enrich_book_data(book_data: dict, isbn: str) -> dict:
    """Fill missing book fields from external APIs. Never raises."""
    try:
        from app.books.enrich import enrich_book

        meta = await enrich_book(isbn)
        if meta:
            enrichable = [
                "title", "subtitle", "author", "isbn13", "isbn10",
                "published_year", "language", "page_count", "cover_url",
                "description", "open_library_id", "google_books_id",
            ]
            for field in enrichable:
                if not book_data.get(field):
                    val = getattr(meta, field, None)
                    if val is not None:
                        book_data[field] = val
    except Exception:
        logger.warning("Enrichment failed for ISBN %s", isbn, exc_info=True)
    return book_data


async def _ensure_user_book(
    session: AsyncSession, user_id: int, book_id: int, source: str | None = None
) -> UserBook:
    result = await session.execute(
        select(UserBook).where(
            UserBook.user_id == user_id, UserBook.book_id == book_id
        )
    )
    ub = result.scalar_one_or_none()
    if ub:
        return ub
    ub = UserBook(user_id=user_id, book_id=book_id, source=source)
    session.add(ub)
    await session.flush()
    return ub


async def _require_user_book(
    session: AsyncSession, user_id: int, book_id: int
) -> UserBook:
    """Return the UserBook link or raise 403 if the user doesn't have this book."""
    result = await session.execute(
        select(UserBook).where(
            UserBook.user_id == user_id, UserBook.book_id == book_id
        )
    )
    ub = result.scalar_one_or_none()
    if not ub:
        raise HTTPException(status_code=403, detail="Book not in your library")
    return ub


async def get_book(session: AsyncSession, book_id: int) -> Book:
    book = await session.get(Book, book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    return book


async def list_books(
    session: AsyncSession,
    user_id: int,
    q: str | None = None,
    author: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Book]:
    # Show books linked to the user via user_books
    stmt = (
        select(Book)
        .join(UserBook, UserBook.book_id == Book.id)
        .where(UserBook.user_id == user_id)
    )
    if q:
        stmt = stmt.where(Book.title.ilike(f"%{q}%"))
    if author:
        stmt = stmt.where(Book.author.ilike(f"%{author}%"))
    stmt = stmt.order_by(Book.created_at.desc()).offset(offset).limit(limit)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def update_book(
    session: AsyncSession, book_id: int, data: BookUpdate, user_id: int
) -> Book:
    book = await get_book(session, book_id)
    await _require_user_book(session, user_id, book_id)

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(book, field, value)

    # Recompute key if title or author changed
    if "title" in update_data or "author" in update_data:
        book.title_author_key = make_title_author_key(book.title, book.author)

    session.add(book)
    await session.commit()
    await session.refresh(book)
    return book


async def enrich_books_by_title_author(
    session: AsyncSession, book_ids: list[int]
) -> int:
    """Enrich books that have no cover or description using title+author search.

    Returns the number of books enriched.
    """
    from app.books.enrich import enrich_by_title_author

    enriched = 0
    for book_id in book_ids:
        book = await session.get(Book, book_id)
        if not book:
            continue
        if book.cover_url and book.description:
            continue

        try:
            meta = await enrich_by_title_author(book.title, book.author)
            if not meta:
                continue
            enrichable = [
                "subtitle", "isbn13", "isbn10", "published_year", "language",
                "page_count", "cover_url", "description", "open_library_id",
                "google_books_id",
            ]
            changed = False
            for field in enrichable:
                if not getattr(book, field, None):
                    val = getattr(meta, field, None)
                    if val is not None:
                        setattr(book, field, val)
                        changed = True
            if changed:
                session.add(book)
                enriched += 1
        except Exception:
            logger.warning("Title+author enrichment failed for book %d", book_id, exc_info=True)

    await session.commit()
    return enriched


async def remove_book(
    session: AsyncSession, book_id: int, user_id: int
) -> None:
    """Remove a book from the user's library. Deletes the book record only if no other users have it."""
    book = await get_book(session, book_id)
    ub = await _require_user_book(session, user_id, book_id)

    await session.delete(ub)
    await session.flush()

    # Delete the book itself only if no users remain linked
    result = await session.execute(
        select(UserBook).where(UserBook.book_id == book_id).limit(1)
    )
    if not result.scalar_one_or_none():
        await session.delete(book)

    await session.commit()
