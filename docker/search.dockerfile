# search service: Python REST API (/search, /health), calls the report service,
# and serves the compiled webapp (SPA) as static files.
# Build context: repo root (see compose.yaml).
#
# Needs the build context named "webapp" = the webapp image. compose.yaml provides it with
#   additional_contexts: { webapp: "service:webapp" }
# Without compose:  docker build -f docker/search.dockerfile \
#                     --build-context webapp=docker-image://exa-demo-webapp:latest .
#
# Assumes: search/pyproject.toml + search/uv.lock, ASGI app at search/app/main.py -> `app`
# (e.g. FastAPI), serving static files from STATIC_DIR.

FROM ghcr.io/astral-sh/uv:0.9 AS uv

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
# The compiled SPA, taken from the webapp image.
COPY --from=webapp --chown=app:app /usr/share/nginx/html /app/static

ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    STATIC_DIR=/app/static \
    REPORT_URL=http://report:8001

USER app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health').status==200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
