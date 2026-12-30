# what are these files??

| file | purpose | build context |
|---|---|---|
| `sandbox.dockerfile` | vibe-coding environment: Node 24 + npm, Python 3.13 + uv, WeasyPrint libs, Claude Code | `docker/` |
| `webapp.dockerfile` | builds the Vue/Vite SPA; final image = static files on unprivileged nginx (:8080). Optional: `search` does not use it | repo root |
| `search.dockerfile` | search API (:8000); builds the SPA from `webapp/` in its own stage and serves it | repo root |
| `report.dockerfile` | report service (:8001), EXA response -> PDF, internal only | repo root |

PS. for clarity, use `sandbox` rather than `dev` for the vibe-coding container.

Images are tagged `${IMAGE_TAG:-latest}` (e.g. `IMAGE_TAG=v0.1.0 docker compose --profile prod build search report`).
To run them outside the repo, without the source, see [`../deploy/README.md`](../deploy/README.md).

## why uv (not plain venv + pip)

- `uv.lock` pins every transitive dependency -> the sandbox and the production image install the exact same versions.
- `uv sync --locked` fails the build if `pyproject.toml` and `uv.lock` disagree.
- each service keeps its **own** `pyproject.toml` + `uv.lock` (not one uv workspace), because each ships as its own container.
- it still creates a normal `.venv` per service, so editors and tools work as usual.

In the sandbox, `search/.venv` and `report/.venv` are Docker volumes (like `webapp/node_modules`):
a Linux venv can't run on the Mac anyway, and the bind mount is slow for thousands of small files.

## report repository (persisted reports)

Generated reports are written to a host folder, one sub-folder per request:
`{REPORTS_HOST_DIR}/{request-running-number}/` (default `REPORTS_HOST_DIR=./repo-reports`, set in the root `.env`).
`compose.yaml` mounts that folder at `/reports` in both `sandbox` and `report`, and the service reads `REPORTS_DIR=/reports`,
so the config is the same in sandbox and prod; only the host path can change.

**Once, on the host, from the project root** (or on the folder `REPORTS_HOST_DIR` points to):

```bash
chmod a+rwx repo-reports
```

Why: on **Linux** a bind mount is the same folder on the same kernel, and write access is checked by numeric uid.
The prod `report` container runs as uid `10001`, which is "others" on your folder (mode `755`) and can't write.
On **macOS** Docker Desktop's file sharing (VirtioFS) does every access as your macOS user, so any container uid can write;
the `chmod` is harmless there, so one instruction covers both. The `sandbox` runs as `dev` (uid `1000`): on Linux it
needs the `chmod` too unless your host uid is also `1000`.

### report database

`report` creates `reports.db` (SQLite) in the same folder when it starts: one row per report in the table `reports`,
with the Exa `request_id`, the status, and the full request and response. `{request-running-number}` is the row's `id`,
zero-padded: `000001/report.pdf`. Read it on the host, from the project root
(macOS includes `sqlite3`; on Debian/Ubuntu: `apt install sqlite3`):

```bash
sqlite3 -readonly repo-reports/reports.db ".schema reports"
sqlite3 -readonly -header -column repo-reports/reports.db \
  "SELECT id, exa_request_id, status, success, failure_reason, pdf_path, created_at FROM reports ORDER BY id DESC;"
```

Searches that failed at Exa are recorded too, without a response or PDF. Many of them may point to a problem at Exa
or with the subscription plan. To count them per day:

```bash
sqlite3 -readonly -header -column repo-reports/reports.db \
  "SELECT date(created_at) AS day, count(*) AS exa_failures FROM reports
   WHERE response_json = 'null' GROUP BY day ORDER BY day DESC;"
```

Output schemas saved by users are in the table `output_schemas`. A deleted one keeps its row, with a `deleted_at` date:

```bash
sqlite3 -readonly -header -column repo-reports/reports.db \
  "SELECT id, name, recommended_mode, created_at, updated_at, deleted_at FROM output_schemas ORDER BY id DESC;"
```

- Use `-readonly`: file locks are not dependable between the host and a container on Docker Desktop. For the same reason,
  do not run the sandbox and prod `report` services at the same time.
- To start over, delete `reports.db` **and** the numbered folders: ids restart at 1, and an existing folder is never overwritten.
  This also deletes the saved output schemas.

## first-time setup inside the sandbox

```bash
cd webapp && npm create vite@latest . -- --template vue && npm install
cd ../search && uv init --app --name search && uv add fastapi "uvicorn[standard]" httpx exa-py
cd ../report && uv init --app --name report && uv add fastapi "uvicorn[standard]" weasyprint jinja2
```

The production Dockerfiles expect `app/main.py` exposing `app` in `search/` and `report/`,
and `package-lock.json` in `webapp/`.
