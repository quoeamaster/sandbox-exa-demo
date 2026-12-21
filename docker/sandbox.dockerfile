# Vibe-coding sandbox for the exa-demo monorepo:
#   webapp/  Vue + Vite (Node.js)
#   search/  Python (uv): REST API + serves the built webapp
#   report/  Python (uv): EXA response -> PDF
#
# Claude Code runs INSIDE this container and only sees /workspace (the repo bind mount).
# Build context: docker/ (nothing from the repo is copied in).

# Stage sources: Node.js binaries and the uv binary (check nodejs.org / astral.sh for newer tags).
FROM node:24-bookworm-slim AS node
FROM ghcr.io/astral-sh/uv:0.9 AS uv

# Same Python minor version as search.dockerfile / report.dockerfile.
FROM python:3.13-bookworm

# Dev tools + the native libraries WeasyPrint needs (pango/harfbuzz/fonts) for the report service.
# If report/ ends up using a pure-Python PDF lib (e.g. reportlab), the pango/harfbuzz lines can go.
RUN apt-get update && apt-get install -y --no-install-recommends \
      git curl jq ripgrep tree tmux ca-certificates xdg-utils \
      libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# Node.js + npm copied from the official image (same Debian base, no apt/nvm needed).
# Vue, Vite etc. are NOT installed here: they live in webapp/package.json.
COPY --from=node /usr/local/bin/node /usr/local/bin/
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
    && node --version && npm --version

# uv + uvx (Python package/venv manager). Python deps live in search/ and report/ pyproject.toml.
COPY --from=uv /uv /uvx /usr/local/bin/

# Non-root user. The volume mount points must exist in the image (owned by dev) so the
# named volumes start out writable by dev instead of root.
RUN useradd -m -s /bin/bash dev \
    && mkdir -p /home/dev/.claude-config /home/dev/.cache/uv \
                /workspace/webapp/node_modules /workspace/search/.venv /workspace/report/.venv \
    && chown -R dev:dev /home/dev /workspace

USER dev
# Shell conveniences for interactive use.
RUN echo "alias ll='ls -la'" >> /home/dev/.bashrc
# Claude Code via the native installer (binary goes to ~/.local/bin, no npm needed).
# Log in interactively on first run (`claude` -> /login); the session persists in CLAUDE_CONFIG_DIR.
RUN curl -fsSL https://claude.ai/install.sh | bash

# UV_LINK_MODE=copy: the uv cache and the .venv volumes are different filesystems, so hardlinks fail.
# UV_PYTHON_DOWNLOADS=never: always use this image's Python 3.13 (matches the production images).
ENV PATH="/home/dev/.local/bin:${PATH}" \
    CLAUDE_CONFIG_DIR=/home/dev/.claude-config \
    UV_CACHE_DIR=/home/dev/.cache/uv \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /workspace

# Keep the container alive; attach with `docker compose exec sandbox bash`
CMD ["sleep", "infinity"]
