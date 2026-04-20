# Quoter

Self-hosted quote manager. Import Kindle highlights, browse your library, get a random quote in your terminal.

Python + FastAPI + SQLite + HTMX. Single container, no build step.

## Features (v0.1)

- **Auth**: register, login, logout (cookie-based JWT, argon2)
- **Books**: CRUD with dedup by ISBN/title+author, enrichment via Open Library + Google Books
- **Quotes**: CRUD, random quote endpoint, content negotiation (JSON/plain text)
- **Import**: Kindle `My Clippings.txt` parser with overlap dedup and idempotent re-import
- **Shell integration**: random quote on terminal open via local cache (zero network latency)
- **Web UI**: dark mode, HTMX, search, keyboard shortcuts (`j` for next quote)
- **Docker**: multi-stage build with uv, single container deploy

## Quick Start (local dev)

```bash
uv sync
cp .env.example .env
# Set a real APP_SECRET:  python3 -c "import secrets; print(secrets.token_urlsafe(64))"
make migrate
make run
```

Open http://localhost:8000 — register, log in, import your clippings.

## Deploy with Docker

```bash
# 1. Clone and configure
git clone <repo> ~/quoter && cd ~/quoter
cp .env.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(64))"  # copy to APP_SECRET in .env

# 2. Build and start
docker compose up -d --build

# 3. Verify
curl http://localhost:8000/health
```

Runs on any Docker host — a VPS, a homelab SBC, or your laptop.

### Backups

A snapshot script copies the database out of Docker and creates a consistent backup on the host:

```bash
# Manual backup (defaults to ./backups)
./scripts/snapshot.sh quoter ./backups

# Weekly cron (Sunday 3am)
0 3 * * 0 /path/to/quoter/scripts/snapshot.sh quoter /home/user/backups
```

Requires `sqlite3` on the host (pre-installed on macOS, `apt install sqlite3` on Linux). Keeps the last 4 backups automatically.

## Shell Integration

Display a random quote every time you open a terminal. See [shell/README.md](shell/README.md) for full setup.

Quick version:

```bash
# 1. Build the local quote cache
python3 scripts/build_quotes.py --url https://your-quoter-host --email you@example.com --password secret

# 2. Source in your shell
echo "source $(pwd)/shell/quoter.zsh" >> ~/.zshrc

# 3. (Optional) Install fortune for O(1) random access
brew install fortune  # or apt-get install fortune-mod
```

## Development

```bash
make run        # uvicorn with --reload on :8000
make test       # pytest
make lint       # ruff check + format check
make format     # ruff auto-fix + format
make migrate    # alembic upgrade head
make migration msg="..."  # alembic autogenerate

# Docker
make docker-build
make docker-up
make docker-down
```

## Project Structure

```
app/
├── main.py           # FastAPI app, routes, health endpoint
├── config.py         # Settings (pydantic-settings, reads .env)
├── db.py             # Async SQLite engine, session, WAL pragmas
├── dependencies.py   # Shared FastAPI dependencies
├── auth/             # fastapi-users: models, backend, manager, schemas
├── books/            # Book CRUD + enrichment (Open Library, Google Books)
├── quotes/           # Quote CRUD + random + fortune export
├── imports/          # Kindle clippings parser + import service
├── templates/        # Jinja2 (HTMX + Alpine.js)
└── static/           # CSS, favicon
scripts/
├── build_quotes.py   # Build local fortune cache from API
└── snapshot.sh       # SQLite backup script
shell/
├── quoter.zsh        # Source from .zshrc for terminal quotes
├── com.user.quoter-sync.plist   # launchd agent (daily cache refresh)
└── README.md         # Detailed shell setup instructions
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
| Deploy | Docker |
