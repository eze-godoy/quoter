from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession

from pydantic import BaseModel

from app.auth.models import User
from app.books import service
from app.books.enrich import BookMeta, enrich_book
from app.books.schemas import BookCreate, BookRead, BookUpdate
from app.dependencies import current_active_user, get_session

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
    return templates.TemplateResponse(request, "books/detail.html", {"user": user, "book": book})
