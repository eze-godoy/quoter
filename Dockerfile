# ── Builder ───────────────────────────────────────────────
FROM python:3.12-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# ── Runtime ───────────────────────────────────────────────
FROM python:3.12-slim

WORKDIR /app
COPY --from=builder /app/.venv .venv/
ENV PATH="/app/.venv/bin:$PATH"

COPY app/ app/
COPY alembic/ alembic/
COPY alembic.ini .
COPY entrypoint.sh .

RUN mkdir -p /app/data

EXPOSE 8000
CMD ["./entrypoint.sh"]
