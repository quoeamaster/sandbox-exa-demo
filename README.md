# Exa demo

Search the web with [Exa](https://exa.ai), get structured answers shaped by an output schema, and keep every
search as a styled PDF report.

- **Create query**: write a query, pick a mode (`auto` / `deep`) and an output schema (built-in or your own), see the results.
- **Report**: every completed search becomes a PDF, ready to download.
- **History**: the latest 100 searches, with their status, request and response.
- **Output schemas**: create, edit and delete your own schemas in the webapp.

## Architecture

```
                 browser
                    |
                    |  HTTP :8000  (SPA + public REST API)
                    v
  +---------------------------------------+          HTTPS           +-------------+
  |            search-service             | -----------------------> |   Exa API   |
  |         (Python, FastAPI)             |   search + outputSchema  |   (SaaS)    |
  |                                       |                          +-------------+
  |  +---------------------------------+  |
  |  |  webapp (Vue + Vite, built      |  |
  |  |  static files, served at "/")   |  |
  |  +---------------------------------+  |
  +---------------------------------------+
                    |
                    |  HTTP :8001  (internal network only)
                    v
  +---------------------------------------+
  |            report-service             |
  |      (Python, FastAPI, WeasyPrint)    |
  +---------------------------------------+
                    |
                    |  files on a mounted volume (REPORTS_DIR)
                    v
  +---------------------------------------+
  |  report repository                    |
  |   - reports.db (SQLite)               |
  |       tables: reports, output_schemas |
  |   - 000001/report.pdf, 000002/...     |
  +---------------------------------------+
```

| component | folder | role | port | reachable from |
|---|---|---|---|---|
| webapp | [`webapp/`](webapp/README.md) | Vue 3 SPA; built into static files that `search` serves | 5173 (dev only) | browser |
| search-service | [`search/`](search/README.md) | public REST API; calls Exa and `report`; serves the SPA | 8000 | browser / clients |
| report-service | [`report/`](report/README.md) | Exa response -> PDF; owns the SQLite database and the PDF files | 8001 | `search` only |
| SQLite | `REPORTS_HOST_DIR` (default `./repo-reports/reports.db`) | report records and saved output schemas | - | `report` only |

Only `search` talks to Exa, and only `report` touches the database and the PDF files.

## Public API (search-service)

Base URL: `http://localhost:8000`. Interactive docs: `http://localhost:8000/docs`.

| method | path | what | uses Exa credits |
|---|---|---|---|
| `GET` | `/health` | liveness check: `{"status": "ok"}` | no |
| `POST` | `/search` | run a search; the answer holds the results, the structured output and the `report_id` | **yes** |
| `GET` | `/schemas` | list the built-in and saved output schemas | no |
| `POST` | `/schemas` | save a new output schema (201) | no |
| `PUT` | `/schemas/{schema_id}` | replace a saved output schema | no |
| `DELETE` | `/schemas/{schema_id}` | soft-delete a saved output schema (204) | no |
| `GET` | `/reports` | the latest 100 searches (history) | no |
| `GET` | `/reports/{report_id}` | everything stored about one search | no |
| `GET` | `/reports/{report_id}/pdf` | download a report's PDF | no |
| `GET` | any other path | the webapp (`index.html` for client-side routes) | no |

Request bodies and examples: [`search/README.md`](search/README.md).

## Run it

On the host, from the root of the cloned repo (the folder with `compose.yaml`): Compose reads `.env` from there,
resolves relative paths such as `./repo-reports` from there, and builds the images from that source.

```bash
cd <path-to-repo>
cp .env.example .env                                    # then set EXA_API_KEY
mkdir -p repo-reports && chmod a+rwx repo-reports       # once (see docker/README.md)

# production images: http://localhost:8000
docker compose --profile prod up -d --build search report

# or the vibe-coding sandbox
docker compose up -d && docker compose exec sandbox bash
```

Inside the sandbox, start each service in its own terminal:

```bash
cd report && uv run uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
cd search && uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
cd webapp && npm run dev -- --host 0.0.0.0     # http://localhost:5173
```

### Standalone deploy (images only)

To run the app outside the repo, from the built images and no source code: copy `deploy/compose.yaml` and
`deploy/.env.example` into a new folder, add `.env` and `repo-reports/`, then `docker compose up -d`.
Steps: [`deploy/README.md`](deploy/README.md).

## More docs

| file | about |
|---|---|
| [`AGENTS.md`](AGENTS.md) | workflow and rules for coding agents (and humans) |
| [`docker/README.md`](docker/README.md) | images, sandbox, report repository, reading `reports.db` |
| [`deploy/README.md`](deploy/README.md) | standalone deploy from the built images, outside the repo |
| [`docs/PRD/`](docs/PRD/) | one product requirement doc per feature |

## License

See [`LICENSE`](LICENSE).
