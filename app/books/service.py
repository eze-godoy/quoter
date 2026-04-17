import re

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.books.models import Book, UserBook
from app.books.schemas import BookCreate, BookUpdate


def make_title_author_key(title: str, author: str) -> str:
    raw = f"{title}{author}".lower()
    return re.sub(r"\s+", "", raw)


async def create_book(
    session: AsyncSession, data: BookCreate, user_id: int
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
        # Ensure user_book link exists
        await _ensure_user_book(session, user_id, existing.id)
        return existing

    book = Book(
        **data.model_dump(exclude_unset=True),
        title_author_key=key,
        created_by=user_id,
    )
    session.add(book)
    await session.flush()
    await _ensure_user_book(session, user_id, book.id)
    await session.commit()
    await session.refresh(book)
    return book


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
    if book.created_by != user_id:
        raise HTTPException(status_code=403, detail="Not your book")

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


async def delete_book(
    session: AsyncSession, book_id: int, user_id: int
) -> None:
    book = await get_book(session, book_id)
    if book.created_by != user_id:
        raise HTTPException(status_code=403, detail="Not your book")
    await session.delete(book)
    await session.commit()
