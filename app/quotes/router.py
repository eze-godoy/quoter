import textwrap

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import func, select

from app.auth.models import User
from app.books import service as book_service
from app.books.models import Book
from app.dependencies import current_active_user, get_session
from app.quotes import service
from app.quotes.models import Quote
from app.quotes.schemas import QuoteCreate, QuoteRead, QuoteUpdate

api_router = APIRouter(prefix="/api/quotes", tags=["quotes"])
html_router = APIRouter(prefix="/quotes", tags=["quotes-html"])
templates = Jinja2Templates(directory="app/templates")


# --- JSON API ---


@api_router.post("", response_model=QuoteRead, status_code=201)
async def create_quote(
    data: QuoteCreate,
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_session),
):
    return await service.create_quote(session, data, user.id)


@api_router.get("", response_model=list[QuoteRead])
async def list_quotes(
    book_id: int | None = None,
    q: str | None = None,
    limit: int = 50,
    offset: int = 0,
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_session),
):
    return await service.list_quotes(session, user.id, book_id=book_id, q=q, limit=limit, offset=offset)


@api_router.get("/fortune", response_class=PlainTextResponse)
async def fortune_export(
    min_length: int = 40,
    max_length: int = 600,
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_session),
):
    """Export all quotes as a fortune-compatible file."""
    stmt = (
        select(Quote.text, Book.author, Book.title)
        .join(Book, Book.id == Quote.book_id)
        .where(Quote.user_id == user.id)
        .where(Quote.deleted_at.is_(None))
        .where(func.length(Quote.text) >= min_length)
        .where(func.length(Quote.text) <= max_length)
        .order_by(Quote.created_at)
    )
    result = await session.execute(stmt)
    rows = result.all()
    if not rows:
        return PlainTextResponse("", status_code=404)
    parts = []
    for text, author, title in rows:
        body = textwrap.fill(text, width=78)
        parts.append(f"{body}\n\n    \u2014 {author}, {title}")
    return PlainTextResponse("\n%\n".join(parts) + "\n")


def _wants_plain_text(request: Request, format: str | None) -> bool:
    if format == "text":
        return True
    accept = request.headers.get("accept", "")
    return "text/plain" in accept and "application/json" not in accept


@api_router.get("/random")
async def random_quote(
    request: Request,
    format: str | None = None,
    book_id: int | None = None,
    min_length: int | None = None,
    max_length: int | None = None,
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_session),
):
    quote = await service.random_quote(
        session, user.id, book_id=book_id, min_length=min_length, max_length=max_length,
    )
    if not quote:
        if _wants_plain_text(request, format):
            return PlainTextResponse("No quotes found.", status_code=404)
        return {"detail": "No quotes found"}

    if _wants_plain_text(request, format):
        book = await book_service.get_book(session, quote.book_id)
        text = f"{quote.text}\n    \u2014 {book.author}, {book.title}"
        return PlainTextResponse(text)

    return QuoteRead.model_validate(quote)


@api_router.get("/random-fragment", response_class=HTMLResponse)
async def random_quote_fragment(
    request: Request,
    variant: str | None = None,
    book_id: int | None = None,
    min_length: int | None = None,
    max_length: int | None = None,
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_session),
):
    quote = await service.random_quote(
        session, user.id, book_id=book_id, min_length=min_length, max_length=max_length,
    )
    if not quote:
        return HTMLResponse('<p class="text-gray-500 text-sm">No quotes yet. <a href="/import" class="text-indigo-400 hover:underline">Import some</a>.</p>')
    book = await book_service.get_book(session, quote.book_id)
    template = "quotes/_quote_hero.html" if variant == "hero" else "quotes/_quote_card.html"
    return templates.TemplateResponse(
        request, template, {"quote": quote, "book_author": book.author, "book_title": book.title},
    )


@api_router.get("/{quote_id}", response_model=QuoteRead)
async def get_quote(
    quote_id: int,
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_session),
):
    return await service.get_quote(session, quote_id, user.id)


@api_router.patch("/{quote_id}", response_model=QuoteRead)
async def update_quote(
    quote_id: int,
    data: QuoteUpdate,
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_session),
):
    return await service.update_quote(session, quote_id, data, user.id)


@api_router.delete("/{quote_id}", status_code=204)
async def delete_quote(
    quote_id: int,
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_session),
):
    await service.delete_quote(session, quote_id, user.id)


# --- HTML pages ---


@html_router.get("", response_class=HTMLResponse)
async def quotes_list_page(
    request: Request,
    book_id: int | None = None,
    q: str | None = None,
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_session),
):
    quotes = await service.list_quotes(session, user.id, book_id=book_id, q=q)
    books = await book_service.list_books(session, user.id)
    ctx = {"user": user, "quotes": quotes, "books": books, "book_id": book_id, "q": q}
    return templates.TemplateResponse(request, "quotes/list.html", ctx)


@html_router.get("/new", response_class=HTMLResponse)
async def quotes_new_page(
    request: Request,
    book_id: int | None = None,
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_session),
):
    books = await book_service.list_books(session, user.id)
    return templates.TemplateResponse(
        request, "quotes/new.html", {"user": user, "books": books, "book_id": book_id}
    )
