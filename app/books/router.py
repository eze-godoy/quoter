import logging

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from pydantic import BaseModel

from app.auth.models import User
from app.books import service
from app.books.enrich import BookMeta, enrich_book
from app.books.models import Book, UserBook
from app.books.schemas import BookCreate, BookRead, BookUpdate
from app.dependencies import current_active_user, get_session
from app.quotes import service as quote_service

logger = logging.getLogger(__name__)

api_router = APIRouter(prefix="/api/books", tags=["books"])
html_router = APIRouter(prefix="/books", tags=["books-html"])
templates = Jinja2Templates(directory="app/templates")


# --- JSON API ---


@api_router.post("", response_model=BookRead, status_code=201)
async def create_book(
    data: BookCreate,
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_session),
):
    return await service.create_book(session, data, user.id)


@api_router.get("", response_model=list[BookRead])
async def list_books(
    q: str | None = None,
    author: str | None = None,
    limit: int = 50,
    offset: int = 0,
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_session),
):
    return await service.list_books(session, user.id, q=q, author=author, limit=limit, offset=offset)


@api_router.get("/{book_id}", response_model=BookRead)
async def get_book(
    book_id: int,
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_session),
):
    return await service.get_book(session, book_id)


@api_router.patch("/{book_id}", response_model=BookRead)
async def update_book(
    book_id: int,
    data: BookUpdate,
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_session),
):
    return await service.update_book(session, book_id, data, user.id)


class EnrichRequest(BaseModel):
    isbn: str


@api_router.post("/enrich")
async def enrich(
    data: EnrichRequest,
    user: User = Depends(current_active_user),
):
    result = await enrich_book(data.isbn)
    if not result:
        return {"detail": "No metadata found for this ISBN"}
    return {k: v for k, v in result.__dict__.items() if v is not None}


async def _enrich_library(user_id: int) -> None:
    """Background task: enrich all unenriched books for a user."""
    from app.db import async_session

    async with async_session() as session:
        stmt = (
            select(Book.id)
            .join(UserBook, UserBook.book_id == Book.id)
            .where(
                UserBook.user_id == user_id,
                Book.cover_url.is_(None),  # noqa: E711
                Book.description.is_(None),  # noqa: E711
            )
        )
        result = await session.execute(stmt)
        book_ids = list(result.scalars().all())

    if not book_ids:
        logger.info("No unenriched books found for user %d", user_id)
        return

    logger.info("Enriching %d books for user %d", len(book_ids), user_id)
    async with async_session() as session:
        enriched = await service.enrich_books_by_title_author(session, book_ids)
    logger.info("Library enrichment done: %d/%d books enriched", enriched, len(book_ids))


@api_router.post("/enrich-library")
async def enrich_library(
    background_tasks: BackgroundTasks,
    user: User = Depends(current_active_user),
):
    background_tasks.add_task(_enrich_library, user.id)
    return {"detail": "Library enrichment started in the background"}


@api_router.delete("/{book_id}", status_code=204)
async def delete_book(
    book_id: int,
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_session),
):
    await service.remove_book(session, book_id, user.id)


# --- HTML pages ---


@html_router.get("", response_class=HTMLResponse)
async def books_list_page(
    request: Request,
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_session),
):
    books = await service.list_books(session, user.id)
    return templates.TemplateResponse(request, "books/list.html", {"user": user, "books": books})


@html_router.get("/new", response_class=HTMLResponse)
async def books_new_page(
    request: Request,
    user: User = Depends(current_active_user),
):
    return templates.TemplateResponse(request, "books/new.html", {"user": user})


@html_router.get("/{book_id}/edit", response_class=HTMLResponse)
async def books_edit_page(
    request: Request,
    book_id: int,
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_session),
):
    book = await service.get_book(session, book_id)
    return templates.TemplateResponse(request, "books/edit.html", {"user": user, "book": book})


@html_router.get("/{book_id}", response_class=HTMLResponse)
async def books_detail_page(
    request: Request,
    book_id: int,
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_session),
):
    book = await service.get_book(session, book_id)
    quotes = await quote_service.list_quotes(session, user.id, book_id=book_id)
    return templates.TemplateResponse(request, "books/detail.html", {"user": user, "book": book, "quotes": quotes})
