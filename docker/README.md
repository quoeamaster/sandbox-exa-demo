# what are these files??

| file | purpose | build context |
|---|---|---|
| `sandbox.dockerfile` | vibe-coding environment: Node 24 + npm, Python 3.13 + uv, WeasyPrint libs, Claude Code | `docker/` |
| `webapp.dockerfile` | builds the Vue/Vite SPA; final image = static files on unprivileged nginx (:8080) | repo root |
| `search.dockerfile` | search API (:8000); copies the SPA out of the webapp image and serves it | repo root + `webapp` image |
| `report.dockerfile` | report service (:8001), EXA response -> PDF, internal only | repo root |

PS. for clarity, use `sandbox` rather than `dev` for the vibe-coding container.

## why uv (not plain venv + pip)

- `uv.lock` pins every transitive dependency -> the sandbox and the production image install the exact same versions.
- `uv sync --locked` fails the build if `pyproject.toml` and `uv.lock` disagree.
- each service keeps its **own** `pyproject.toml` + `uv.lock` (not one uv workspace), because each ships as its own container.
- it still creates a normal `.venv` per service, so editors and tools work as usual.

In the sandbox, `search/.venv` and `report/.venv` are Docker volumes (like `webapp/node_modules`):
a Linux venv can't run on the Mac anyway, and the bind mount is slow for thousands of small files.

## first-time setup inside the sandbox

```bash
cd webapp && npm create vite@latest . -- --template vue && npm install
cd ../search && uv init --app --name search && uv add fastapi "uvicorn[standard]" httpx exa-py
cd ../report && uv init --app --name report && uv add fastapi "uvicorn[standard]" weasyprint jinja2
```

The production Dockerfiles expect `app/main.py` exposing `app` in `search/` and `report/`,
and `package-lock.json` in `webapp/`.
