# search-service

The public REST API (`/search`, `/schemas`, `/reports`, `/health`). It calls Exa, and it calls the internal
[`report`](../report/README.md) service to create and fetch reports and saved schemas. It also serves the built webapp.
Python 3.13, uv, FastAPI.

| file | what |
|---|---|
| `app/main.py` | FastAPI app and every endpoint |
| `app/models.py` | request / response models; checks a request before any Exa call |
| `app/exa_search.py` | the Exa call and the mapping of its answer |
| `app/output_schemas.py` | built-in output schemas (`article_key_facts`, `text_briefing`), their extractors, schema checks |
| `app/report_client.py` | every call to the `report` service |
| `app/spa.py` | serves the built SPA with a fallback to `index.html` for client-side routes |

## Run and test

From `search/`:

| step | command |
|---|---|
| install | `uv sync` |
| run (dev, autoreload) | `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload` |
| test (Exa tests are skipped) | `uv run pytest` |

| setting | default | what |
|---|---|---|
| `EXA_API_KEY` | none, required | read from the root `.env` |
| `REPORT_URL` | `http://localhost:8001` | the `report` service (`http://report:8001` in compose) |
| `STATIC_DIR` | `/app/static` | the built SPA; not served if the folder does not exist |

## Flow: search -> report

```
   client / webapp           search-service                 Exa API         report-service
         |                         |                            |                  |
         |  POST /search           |                            |                  |
         |------------------------>|                            |                  |
         |                         | 1. check the body          |                  |
         |                         |    (422, no credits used)  |                  |
         |                         |                            |                  |
         |                         | 2. only with schema_id:    |                  |
         |                         |    GET /schemas/{id} ------------------------>|
         |                         |<----------------------------------------------|
         |                         |    (unknown id -> 422)     |                  |
         |                         |                            |                  |
         |                         | 3. search + outputSchema   |                  |
         |                         |--------------------------->|                  |
         |                         |<---------------------------|                  |
         |                         |                            |                  |
         |                         | 4a. Exa failed:            |                  |
         |                         |    POST /reports/failed-searches ------------>| INSERT reports
         |  502 + detail           |                            |                  | (status failed)
         |<------------------------|                            |                  |
         |                         |                            |                  |
         |                         | 4b. Exa answered:          |                  |
         |                         |    POST /reports {request, response} -------->| INSERT reports
         |                         |                            |                  | build report model
         |                         |                            |                  | render PDF
         |                         |                            |                  | write 00000N/report.pdf
         |                         |<------------------------- 201 {report_id} ----| UPDATE status done
         |  200 {results, output,  |                            |                  |
         |       report_id,        |                            |                  |
         |       report_error}     |                            |                  |
         |<------------------------|                            |                  |
         |                         |                            |                  |
         |  GET /reports/{id}/pdf  |                            |                  |
         |------------------------>|  GET /reports/{id}/pdf ---------------------->| read record + file
         |<--- application/pdf ----|<----------------------------------------------|
```

`report-service` reads and writes the SQLite database (`reports.db`) and the PDF files; `search` never touches them.

- A report problem never fails a search that was already paid for: `/search` still answers 200, with
  `report_id: null` and the reason in `report_error`.
- `/schemas` and `/reports` are passed through to `report`. When `report` is down they answer 502;
  an unknown id answers 404.

```
  search-service                                report-service
  +---------------------------+  HTTP :8001     +-------------------------------+
  | /search                   | --------------> | POST /reports                 |
  |                           | --------------> | POST /reports/failed-searches |
  |                           | --------------> | GET  /schemas/{id}            |
  | /reports, /reports/{id},  | --------------> | GET  /reports, /reports/{id}, |
  | /reports/{id}/pdf         |                 |      /reports/{id}/pdf        |
  | /schemas, /schemas/{id}   | --------------> | GET/POST/PUT/DELETE /schemas  |
  +---------------------------+                 +-------------------------------+
```

## API

Interactive docs: `http://localhost:8000/docs`.

| method | path | what | Exa credits |
|---|---|---|---|
| `GET` | `/health` | `{"status": "ok"}` | no |
| `POST` | `/search` | run a search and create its report | **yes** |
| `GET` | `/schemas` | built-in schemas (`"id": null`, sorted by name), then saved ones (newest first) | no |
| `POST` | `/schemas` | save a schema; 201 with the new `id` | no |
| `PUT` | `/schemas/{schema_id}` | replace a saved schema | no |
| `DELETE` | `/schemas/{schema_id}` | soft delete; 204, past reports are kept | no |
| `GET` | `/reports` | the latest 100 searches, newest first | no |
| `GET` | `/reports/{report_id}` | every stored column of one search | no |
| `GET` | `/reports/{report_id}/pdf` | the report's PDF | no |

`/schemas` answers 503 when `EXA_API_KEY` is not set, even though it never calls Exa.

### POST /search

| field | type | notes |
|---|---|---|
| `query` | string, 1-2000 chars | required |
| `mode` | `"auto"` (default) or `"deep"` | sent to Exa as `type` |
| `objective` | string | optional |
| `output_schema` | string or JSON schema | inline schema; a string becomes `{"type": "text", "description": ...}` |
| `schema_name` | string | a built-in schema, e.g. `text_briefing`, `article_key_facts` |
| `schema_id` | integer | a saved schema |
| `system_prompt` | string | only with a schema |
| `additional_queries` | 1-5 strings | `"deep"` only |

Send at most one of `output_schema`, `schema_name` and `schema_id`. Unknown fields answer 422.

```bash
# this uses Exa credits
curl -X POST localhost:8000/search -H "Content-Type: application/json" \
  -d '{"query": "AI startups", "schema_name": "text_briefing"}'
curl -X POST localhost:8000/search -H "Content-Type: application/json" \
  -d '{"query": "AI startups", "schema_id": 1}'
```

The answer: `request_id`, `mode`, `results` (title, url, published_date, author, highlights), `output`
(`content` + `grounding`, only with a schema), `extracted` (built-in schemas with an extractor), and
`report_id` or `report_error`.

### Output schemas

None of these calls uses Exa credits, but `report` must be running.

```bash
# save: 201, the answer holds the new id
curl -X POST localhost:8000/schemas -H "Content-Type: application/json" -d '{
  "name": "company_funding", "description": "Funding per company", "recommended_mode": "deep",
  "schema": { "type": "object", "properties": { "verdict": { "type": "string" } } } }'

curl localhost:8000/schemas                 # list
curl -X PUT localhost:8000/schemas/1 -H "Content-Type: application/json" -d '{
  "name": "company_funding", "description": "Changed", "schema": { "type": "text", "description": "A summary" } }'
curl -i -X DELETE localhost:8000/schemas/1  # 204; soft delete, past reports are kept
```

`PUT` replaces everything: a `recommended_mode` that is left out becomes `auto`.

### Reports

```bash
curl localhost:8000/reports                      # history: latest 100
curl localhost:8000/reports/1                    # one record, with request_json and response_json
curl -OJ localhost:8000/reports/1/pdf            # saves report-000001.pdf
```
