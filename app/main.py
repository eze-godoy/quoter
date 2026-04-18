from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.auth.backend import auth_backend
from app.auth.models import User
from app.auth.router import fastapi_users
from app.auth.schemas import UserCreate, UserRead, UserUpdate
from app.books.router import api_router as books_api_router
from app.books.router import html_router as books_html_router
from app.quotes.router import api_router as quotes_api_router
from app.quotes.router import html_router as quotes_html_router
from app.imports.router import api_router as imports_api_router
from app.imports.router import html_router as imports_html_router
from app.dependencies import current_optional_user

app = FastAPI(title="Quoter", version="0.1.0")
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

# Auth API routes
app.include_router(
    fastapi_users.get_auth_router(auth_backend),
    prefix="/auth/jwt",
    tags=["auth"],
)
app.include_router(
    fastapi_users.get_register_router(UserRead, UserCreate),
    prefix="/auth",
    tags=["auth"],
)
app.include_router(
    fastapi_users.get_users_router(UserRead, UserUpdate),
    prefix="/auth",
    tags=["auth"],
)

# Books
app.include_router(books_api_router)
app.include_router(books_html_router)

# Quotes
app.include_router(quotes_api_router)
app.include_router(quotes_html_router)

# Imports
app.include_router(imports_api_router)
app.include_router(imports_html_router)


@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}


@app.get("/", response_class=HTMLResponse)
async def index(request: Request, user: User | None = Depends(current_optional_user)):
    if not user:
        return RedirectResponse("/login")
    return templates.TemplateResponse(request, "index.html", {"user": user})


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse(request, "auth/login.html", {"user": None})


@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    return templates.TemplateResponse(request, "auth/register.html", {"user": None})
