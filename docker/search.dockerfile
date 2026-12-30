# search service: Python REST API (/search, /health), calls the report service,
# and serves the compiled webapp (SPA) as static files.
# Build context: repo root (see compose.yaml). Self-contained (PRD 013): the SPA is built here from webapp/,
# so the image always holds the webapp of the same commit, and needs no other image.
#   docker build -f docker/search.dockerfile -t exa-demo-search .
#
# Assumes: search/pyproject.toml + search/uv.lock, ASGI app at search/app/main.py -> `app`
# (e.g. FastAPI), serving static files from STATIC_DIR; webapp/package.json + package-lock.json.

FROM ghcr.io/astral-sh/uv:0.9 AS uv

# ---- spa: build the webapp -> /src/dist (same steps as docker/webapp.dockerfile) ----
FROM node:24-bookworm-slim AS spa
WORKDIR /src
COPY webapp/package.json webapp/package-lock.json ./
RUN npm ci
COPY webapp/ ./
RUN npm run build

# ---- build: resolve deps into /app/.venv ----
FROM python:3.13-slim-bookworm AS build
COPY --from=uv /uv /usr/local/bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app

# Deps only (cached until pyproject.toml / uv.lock change).
COPY search/pyproject.toml search/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project

COPY search/ ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev

# ---- runtime ----
FROM python:3.13-slim-bookworm
RUN useradd --system --uid 10001 --no-create-home app
WORKDIR /app

COPY --from=build --chown=app:app /app /app
# The compiled SPA, from the spa stage above.
COPY --from=spa --chown=app:app /src/dist /app/static

ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    STATIC_DIR=/app/static \
    REPORT_URL=http://report:8001

USER app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health').status==200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
