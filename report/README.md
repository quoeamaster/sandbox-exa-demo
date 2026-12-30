# report-service

Internal service: it turns an Exa search request and response into a styled PDF and keeps it. It also owns the
SQLite database: the report records and the output schemas that users save. Python 3.13, uv, FastAPI, Jinja2, WeasyPrint.

**Not public.** Only [`search`](../search/README.md) calls it. In the prod compose setup it has no published port.

## How a report is made

```
  POST /reports {request, response}
           |
           v
  +------------------+    INSERT reports (status = pending)     +---------------------+
  |  app/main.py     | ---------------------------------------> |  reports.db         |
  +------------------+    -> the id                             |  (app/database.py)  |
           |                                                    +---------------------+
           v                                                               ^
  +------------------------------+                                         |
  |  app/transform.py            |  picks an engine by the schema's shape  |
  |   app/engines/               |  (article_key_facts, else generic)      |
  |   -> Report model            |                                         |
  +------------------------------+                                         |
           |                                                               |
           v                                                               |
  +------------------------------+                                         |
  |  app/compose.py, render.py   |  Jinja2 templates + CSS (app/assets/)   |
  |  charts.py, theme.py         |  inline SVG charts                      |
  |   -> HTML -> PDF (WeasyPrint)|                                         |
  +------------------------------+                                         |
           |                                                               |
           v                                                               |
  +------------------------------+                                         |
  |  app/storage.py              |  writes REPORTS_DIR/00000N/report.pdf   |
  +------------------------------+                                         |
           |                                                               |
           +------------------  UPDATE status = done / failed  ------------+
           |
           v
  201 {"report_id": N}
```

The record is inserted first: it gives the id, and it keeps the (paid) Exa response even if the PDF fails.
A failed report keeps `status = failed` and a `failure_reason`.

| file | what |
|---|---|
| `app/main.py` | FastAPI app and every endpoint |
| `app/models.py` | the Exa request / response as received, and the report model |
| `app/transform.py`, `app/engines/` | Exa response -> report model; one engine per schema shape |
| `app/compose.py`, `app/render.py`, `app/charts.py`, `app/theme.py`, `app/assets/` | report model -> HTML -> PDF |
| `app/storage.py` | PDF files in the report repository |
| `app/database.py` | SQLite: tables `reports` and `output_schemas` |
| `app/sample.py`, `app/sample_report.py` | write sample PDFs by hand (no Exa call) |

To support a new schema shape, add an engine: see the docstring of `app/engines/__init__.py`.

## Run and test

From `report/`:

| step | command |
|---|---|
| install | `uv sync` |
| run (dev, autoreload) | `uv run uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload` |
| test | `uv run pytest` |
| style sample PDF | `uv run python -m app.sample /tmp/sample.pdf` |
| PDF from saved JSON files | `uv run python -m app.sample_report request.json response.json out/` |

| setting | default | what |
|---|---|---|
| `REPORTS_DIR` | `/reports` | the report repository: `reports.db` and one folder per report |

The database is created when the service starts. Reading it from the host: see
[`docker/README.md`](../docker/README.md#report-database).

## API (internal)

Interactive docs: `http://localhost:8001/docs` (sandbox only).

| method | path | what | answers |
|---|---|---|---|
| `GET` | `/health` | liveness check | 200 `{"status": "ok"}` |
| `POST` | `/reports` | render and save the report of a completed search | 201 `{"report_id": N}`; 422 no engine / no output; 500 render failed |
| `POST` | `/reports/failed-searches` | record a search that failed at Exa (no PDF) | 201 `{"report_id": N}` |
| `GET` | `/reports?exa_request_id=&limit=` | records, newest first; `limit` 1-500 | 200 list |
| `GET` | `/reports/{report_id}` | every column of one record (JSON columns as strings) | 200; 404 |
| `GET` | `/reports/{report_id}/pdf` | the PDF, as `report-00000N.pdf` | 200; 404 no record / no PDF / file gone |
| `GET` | `/schemas` | saved output schemas, newest first | 200 list |
| `POST` | `/schemas` | save an output schema | 201 with `id` |
| `GET` | `/schemas/{schema_id}` | one saved schema | 200; 404 |
| `PUT` | `/schemas/{schema_id}` | replace a saved schema under the same id | 200; 404 |
| `DELETE` | `/schemas/{schema_id}` | soft delete (`deleted_at` is set, the row stays) | 204; 404 |

`search` checks schemas before it sends them, so `report` only checks the field types.

Bodies:

```jsonc
// POST /reports: the search request as sent, and the POST /search response unchanged
{ "request": { "query": "...", "mode": "auto", "output_schema": { ... } }, "response": { ... } }

// POST /reports/failed-searches
{ "request": { "query": "..." }, "error": "Exa search failed: ..." }

// POST /schemas, PUT /schemas/{id}
{ "name": "company_funding", "description": "Funding per company", "recommended_mode": "deep",
  "schema": { "type": "object", "properties": { "verdict": { "type": "string" } } } }
```
