import logging

from fastapi import APIRouter, BackgroundTasks, Depends, Request, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.dependencies import current_active_user, get_session
from app.imports.service import ImportResult, import_kindle_clippings

logger = logging.getLogger(__name__)

api_router = APIRouter(prefix="/api/import", tags=["import"])
html_router = APIRouter(tags=["import-html"])
templates = Jinja2Templates(directory="app/templates")


async def _enrich_new_books(book_ids: list[int]) -> None:
    """Background task: enrich newly created books by title+author."""
    from app.books.service import enrich_books_by_title_author
    from app.db import async_session

    logger.info("Background enrichment starting for %d books", len(book_ids))
    async with async_session() as session:
        enriched = await enrich_books_by_title_author(session, book_ids)
    logger.info("Background enrichment done: %d/%d books enriched", enriched, len(book_ids))


@api_router.post("/kindle-clippings")
async def upload_kindle_clippings(
    file: UploadFile,
    background_tasks: BackgroundTasks,
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    content = await file.read()
    result: ImportResult = await import_kindle_clippings(session, content, user.id)

    if result.created_book_ids:
        background_tasks.add_task(_enrich_new_books, result.created_book_ids)

    return {
        "books_created": result.books_created,
        "books_matched": result.books_matched,
        "quotes_created": result.quotes_created,
        "quotes_duplicate": result.quotes_duplicate,
        "entries_parsed": result.entries_parsed,
        "entries_skipped": result.entries_skipped,
        "errors": result.errors,
    }


@html_router.get("/import", response_class=HTMLResponse)
async def import_page(
    request: Request,
    user: User = Depends(current_active_user),
):
    return templates.TemplateResponse(request, "import.html", {"user": user})
