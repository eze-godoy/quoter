# Quoter

Self-hosted quote manager. Import Kindle highlights, browse your library, get a random quote in your terminal.

Python + FastAPI + SQLite + HTMX. Single container, no build step.

## Quick Start

```bash
# 1. Install dependencies
uv sync

# 2. Create .env from template
cp .env.example .env
# Edit .env and set a real APP_SECRET:
#   python3 -c "import secrets; print(secrets.token_urlsafe(64))"

# 3. Run database migrations
make migrate

# 4. Start the dev server
make run
```

Open http://localhost:8000 — register an account, then log in.

## What Works (v0.1 in progress)

- **Auth**: register, login, logout (cookie-based JWT)
- **Books**: add manually, list, view detail, edit, delete. Dedup by ISBN and title+author
- **Web UI**: dark mode, HTMX forms, responsive

### Coming next (Phase 2)

- Book enrichment via Open Library / Google Books (auto-fill from ISBN)
- Quotes CRUD + random quote endpoint
- Kindle `My Clippings.txt` import with dedup
- Shell integration (random quote on terminal open)
- Docker deploy

## Development

```bash
make run        # uvicorn with --reload on :8000
make test       # pytest
make lint       # ruff check + format check
make format     # ruff auto-fix + format

# Database
make migrate              # alembic upgrade head
make migration msg="..."  # alembic autogenerate
```

## Project Structure

```
app/
├── main.py           # FastAPI app, routes, lifespan
├── config.py         # Settings (pydantic-settings, reads .env)
├── db.py             # Async SQLite engine, session, WAL pragmas
├── dependencies.py   # Shared FastAPI dependencies
├── auth/             # fastapi-users: models, backend, manager, schemas
├── books/            # Book CRUD: models, schemas, service, router
├── quotes/           # (Phase 2) Quote CRUD + random
├── imports/          # (Phase 2) Kindle clippings parser + import
├── templates/        # Jinja2 templates (HTMX + Alpine.js)
└── static/           # Minimal CSS
```

## Tech Stack

| Layer | Choice |
|-------|--------|
| Language | Python 3.12 |
| Package manager | uv |
| Web framework | FastAPI (async) |
| ORM | SQLModel + Alembic |
| Database | SQLite (WAL mode) |
| Auth | fastapi-users (cookie + JWT, argon2) |
| Frontend | Jinja2 + HTMX 2 + Alpine.js + Tailwind (CDN) |
| Deploy | Docker + Tailscale (planned) |
