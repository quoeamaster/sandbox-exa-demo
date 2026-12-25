# report service: turns an EXA search response into a PDF. Internal only (called by search).
# Build context: repo root (see compose.yaml).
#
# Assumes: report/pyproject.toml + report/uv.lock, ASGI app at report/app/main.py -> `app`
# (e.g. FastAPI) with a /health endpoint, and WeasyPrint for HTML -> PDF.

FROM ghcr.io/astral-sh/uv:0.9 AS uv

# ---- build: resolve deps into /app/.venv ----
FROM python:3.13-slim-bookworm AS build
COPY --from=uv /uv /usr/local/bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app

COPY report/pyproject.toml report/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project

COPY report/ ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev

# ---- runtime ----
FROM python:3.13-slim-bookworm

# Native libs for WeasyPrint (drop them if you switch to a pure-Python PDF lib such as reportlab).
RUN apt-get update && apt-get install -y --no-install-recommends \
      libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --system --uid 10001 --no-create-home app \
    && mkdir -p /reports && chown app:app /reports
WORKDIR /app
COPY --from=build --chown=app:app /app /app

ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    REPORTS_DIR=/reports

USER app
EXPOSE 8001
HEALTHCHECK --interval=15s --timeout=3s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8001/health').status==200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
