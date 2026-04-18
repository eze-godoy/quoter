from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.books import service as book_service
from app.dependencies import current_active_user, get_session
from app.quotes import service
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
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_session),
):
    quotes = await service.list_quotes(session, user.id, book_id=book_id)
    books = await book_service.list_books(session, user.id)
    return templates.TemplateResponse(
        request, "quotes/list.html", {"user": user, "quotes": quotes, "books": books, "book_id": book_id}
    )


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
