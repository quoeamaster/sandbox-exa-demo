# 007 · search · Create report after search

- **Service:** `search` (Python 3.13, FastAPI), plus one small endpoint in `report` and a small display change in `webapp`
- **Status:** Approved (2026-12-28)
- **Type:** single PRD (one PR, 3 source files in `search`, 2 in `report`, 2 in `webapp`, plus tests)
- **Depends on:** `005d-report-save-report-records-in-sqlite` (merged)

## Goal

Every completed Exa search creates a report automatically. `POST /search` returns the `report_id`, and the
Create query page shows it. The search is already paid for, so its response is always worth keeping.
A search that fails at Exa creates no report, but is recorded, so these failures can be counted.

```
webapp -> POST /search -> Exa -> success -> POST {REPORT_URL}/reports -> report_id
                              |            <- 200, search response + report_id (or report_error)
                              -> failure -> POST {REPORT_URL}/reports/failed-searches (record only, no PDF)
                                           <- 502, as today
```

## Scope

**In**
- `search` calls the `report` service after each completed search, with or without a schema.
- `search` records each search that failed at Exa, through a new record-only endpoint of `report`.
- Two new fields in the `POST /search` response: `report_id` and `report_error`.
- The Create query page shows the report id, or why there is no report.

**Out**
- The download button, and passing `report`'s list and download endpoints through `search` (next PR).
- The history view.
- Any other change to the `report` service, including its table.
- Showing or alerting on the number of Exa failures: for now they are counted with `sqlite3`.
- Background jobs, retries, an option to switch reports off.

## Requirements

1. **When:** after Exa has answered and the response is mapped, before `POST /search` returns. The user waits
   for it: rendering takes under 1 s for the two saved sample responses (measured in the sandbox).
2. **What is sent** to `POST {REPORT_URL}/reports`:
   - `request`: the fields the client sent, with `output_schema` always the full JSON schema (resolved when
     the client sent a `schema_name`, which is sent too);
   - `response`: the search response, without `report_id` and `report_error`.
3. **A report problem never fails the search.** The results are still returned with `200`; `report_id` is
   null and `report_error` says why. The problem is also logged.
4. **Timeout:** 30 s, then the search returns without a report id.
5. **Configuration:** `REPORT_URL`, already set in `compose.yaml` and the prod image. Default when unset:
   `http://localhost:8001`.
6. **When Exa fails:** `search` does not call `POST /reports`. It sends the request and the error message to
   `POST /reports/failed-searches`, then answers `502` as today. If recording fails, that is only logged: the
   user still gets the Exa error. Timeout: 5 s, as nothing is rendered.

### What ends up in the database

| case | `POST /search` | record in `reports` |
|---|---|---|
| report created | `200`, `report_id` | `done`, `success = 1` |
| no schema, unsupported schema, or no usable output | `200`, `report_error` | `failed`, `success = 0`, with the reason |
| rendering fails | `200`, `report_error` | `failed`, `success = 0`, with the reason |
| `report` service is down | `200`, `report_error` | **none**: only `report` writes to the database |
| `report` answers after the timeout | `200`, `report_error` | written by `report` anyway |
| Exa itself fails | `502`, as today | `failed`, `success = 0`, with Exa's error; no PDF |
| Exa fails and `report` is down | `502`, as today | **none** |
| `EXA_API_KEY` is not set | `503`, as today | none: Exa was not called |
| invalid search request | `422`, as today | none: no search took place |

Only the `article_key_facts` schema has a report today, so every search without it leaves a `failed` record.
That is expected: the record keeps the response.

## API

### `search`: `POST /search`

Two fields are added, the rest is unchanged.

| field | type | note |
|---|---|---|
| `report_id` | integer or null | id of the created report |
| `report_error` | string or null | why there is no report; null when there is one |

```json
{ "request_id": "e99e…", "mode": "auto", "results": [], "output": {}, "extracted": {},
  "report_id": 12, "report_error": null }
```

### `report`: `POST /reports/failed-searches` (new, internal)

Adds a record for a search that failed at Exa. It builds no report and writes no file.

- Body: `{ "request": ExaRequest, "error": "Exa search failed: …" }`; `request` as in requirement 2.
- `201`: `{ "report_id": 13 }`.
- The record: `status = failed`, `success = 0`, `failure_reason` = the error, `exa_request_id` and `pdf_path`
  null, `response_json` = the JSON value `null` (the column may not be empty, and there is no response).

These records also appear in `GET /reports`. To count them per day, on the host:

```bash
sqlite3 -readonly -header -column repo-reports/reports.db \
  "SELECT date(created_at) AS day, count(*) AS exa_failures FROM reports
   WHERE response_json = 'null' GROUP BY day ORDER BY day DESC;"
```

## UI: Create query page

It follows the existing result box; no new component.

- **Report created:** the id joins the summary line, in the same style as `request_id`:
  `HTTP 200 · 4210 ms · 10 results · request_id e99e… · report_id 12`
- **No report:** the box stays green, because the search worked. A second line in amber, the colour the page
  already uses for hints, reads: `No report: the request has no outputSchema`.
- **Exa failed:** unchanged, the red box with the error.
- The JSON viewer shows both fields by itself.

The next PR replaces the plain id with a download button.

## Files

```
search/app/report_client.py        # REPORT_URL, create a report, record a failed search
search/app/models.py               # SearchResponse: + report_id, report_error
search/app/main.py                 # after the search: create the report, or record the Exa failure
search/tests/conftest.py           # a fake report service for every test: no network
search/tests/test_report_client.py, test_search_api.py (updated)
report/app/main.py                 # + POST /reports/failed-searches
report/app/database.py             # + insert a failed search
report/tests/test_database.py, test_reports_api.py (updated)
docker/README.md                   # + the query that counts Exa failures
webapp/src/types/search.ts         # + the two fields
webapp/src/views/CreateQueryView.vue   # show the id or the reason
```

No new dependency: `httpx` is already one of `search`.

## Acceptance criteria

- `uv run pytest` passes in `search/` and `report/`, with no call to Exa or to a real `report` service. Tests cover:
  - a successful report: `report_id` is set, `report_error` is null;
  - the body sent to `report`: the resolved schema, the unchanged response, without the two new fields;
  - a search without a schema still calls `report`;
  - `422`, `500`, service down, timeout and an unreadable answer: the search returns `200` with its results
    and a `report_error`;
  - when Exa fails: `POST /reports` is not called, the failure is recorded with the request and the error, and
    the answer is `502`, also when `report` is down;
  - an invalid request or a missing `EXA_API_KEY` calls neither endpoint;
  - `report`: a failed search adds a `failed` record with its reason, creates no folder, and its PDF download
    gives `404`.
- `npm run build` passes in `webapp/`.
- **Manual, by the owner** (uses Exa credits), with `search` and `report` running:
  - a search with `article_key_facts` shows its `report_id` on the page, and
    `SELECT id, exa_request_id, status, success, failure_reason FROM reports ORDER BY id DESC LIMIT 1;`
    shows a new `done` record with the same `request_id`;
  - a search without a schema shows `No report: …`, and the same `SELECT` shows a new `failed` record;
  - an Exa failure (e.g. `search` started with `EXA_API_KEY=invalid`, which costs nothing) shows the error on
    the page and adds a `failed` record with Exa's message;
  - with `report` stopped, a search still shows its results.

## Decisions

Owner's answer, 2026-12-28:

- **Exa failures get a record too**, to see how often they happen: many of them may point to a problem at Exa
  or with the subscription plan. Report generation is skipped for them; it always runs when Exa succeeded.

Following from this:

- `search` reports the failure to a new, record-only endpoint of `report`. It does not write to `reports.db`
  itself: `report` stays the only writer (PRD 005d), and `search` has no access to the reports folder.
- The table does not change, so the existing `reports.db` keeps working without a migration.

## Open questions

- None.
