import logging
from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.books.models import Book, UserBook
from app.books.service import make_title_author_key
from app.imports.kindle import ClippingEntry, ParseResult, dedup_overlapping, filter_highlights, parse_clippings
from app.quotes.models import Quote

logger = logging.getLogger(__name__)


@dataclass
class ImportResult:
    books_created: int = 0
    books_matched: int = 0
    quotes_created: int = 0
    quotes_duplicate: int = 0
    errors: list[str] = field(default_factory=list)
    entries_parsed: int = 0
    entries_skipped: int = 0
    created_book_ids: list[int] = field(default_factory=list)


async def import_kindle_clippings(
    session: AsyncSession, file_bytes: bytes, user_id: int
) -> ImportResult:
    """Parse a My Clippings.txt file and upsert books + quotes."""
    raw = file_bytes.decode("utf-8-sig")
    parsed: ParseResult = parse_clippings(raw)
    highlights = filter_highlights(parsed.entries)
    deduped = dedup_overlapping(highlights)

    result = ImportResult(
        entries_parsed=len(parsed.entries),
        entries_skipped=parsed.skipped,
    )

    # Cache book lookups to avoid repeated queries within the same import
    book_cache: dict[str, int] = {}  # title_author_key -> book_id

    for entry in deduped:
        try:
            book_id, book_created = await _resolve_book(session, entry, user_id, book_cache)
            if book_created:
                result.books_created += 1
                result.created_book_ids.append(book_id)
            else:
                result.books_matched += 1
            created = await _upsert_quote(session, entry, book_id, user_id)
            if created:
                result.quotes_created += 1
            else:
                result.quotes_duplicate += 1
        except Exception as e:
            logger.warning("Failed to import entry: %s", e, exc_info=True)
            result.errors.append(f"{entry.title}: {e}")

    await session.commit()
    return result


async def _resolve_book(
    session: AsyncSession,
    entry: ClippingEntry,
    user_id: int,
    cache: dict[str, int],
) -> tuple[int, bool]:
    """Find or create a book for the clipping entry. Returns (book_id, was_created)."""
    key = make_title_author_key(entry.title, entry.author)

    if key in cache:
        return cache[key], False

    # Look up existing book
    stmt = select(Book).where(Book.title_author_key == key)
    result = await session.execute(stmt)
    book = result.scalar_one_or_none()

    if book:
        cache[key] = book.id
        await _ensure_user_book(session, user_id, book.id, source="kindle")
        return book.id, False

    # Create new book
    book = Book(
        title=entry.title,
        author=entry.author,
        title_author_key=key,
        created_by=user_id,
    )
    session.add(book)
    await session.flush()
    cache[key] = book.id
    await _ensure_user_book(session, user_id, book.id, source="kindle")
    return book.id, True


async def _ensure_user_book(
    session: AsyncSession, user_id: int, book_id: int, source: str | None = None
) -> None:
    result = await session.execute(
        select(UserBook).where(UserBook.user_id == user_id, UserBook.book_id == book_id)
    )
    if not result.scalar_one_or_none():
        session.add(UserBook(user_id=user_id, book_id=book_id, source=source))
        await session.flush()


async def _upsert_quote(
    session: AsyncSession,
    entry: ClippingEntry,
    book_id: int,
    user_id: int,
) -> bool:
    """Insert a quote if it doesn't exist. Returns True if created, False if duplicate."""
    # Check for existing by content_hash
    result = await session.execute(
        select(Quote).where(
            Quote.user_id == user_id,
            Quote.book_id == book_id,
            Quote.content_hash == entry.content_hash,
        )
    )
    if result.scalar_one_or_none():
        return False

    location = None
    if entry.loc_start is not None:
        location = f"loc {entry.loc_start}"
        if entry.loc_end is not None:
            location = f"loc {entry.loc_start}-{entry.loc_end}"
    elif entry.page is not None:
        location = f"p. {entry.page}"

    quote = Quote(
        user_id=user_id,
        book_id=book_id,
        text=entry.text,
        location=location,
        content_hash=entry.content_hash,
        highlighted_at=entry.highlighted_at,
        source="kindle",
    )
    session.add(quote)
    await session.flush()
    return True
