# 007 · search · Create report after search

- **Service:** `search` (Python 3.13, FastAPI), plus a small display change in `webapp`
- **Status:** Draft, awaiting approval
- **Type:** single PRD (one PR, 3 source files in `search`, 2 in `webapp`, plus tests)
- **Depends on:** `005d-report-save-report-records-in-sqlite` (must be merged first)

## Goal

Every completed Exa search creates a report automatically. `POST /search` returns the `report_id`, and the
Create query page shows it. The search is already paid for, so its response is always worth keeping.

```
webapp -> POST /search -> Exa -> response -> POST {REPORT_URL}/reports -> report_id
       <- search response + report_id (or report_error)
```

## Scope

**In**
- `search` calls the `report` service after each completed search, with or without a schema.
- Two new fields in the `POST /search` response: `report_id` and `report_error`.
- The Create query page shows the report id, or why there is no report.

**Out**
- The download button, and passing `report`'s list and download endpoints through `search` (next PR).
- The history view.
- Any change to the `report` service.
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

### What ends up in the database

| case | `POST /search` | record in `reports` |
|---|---|---|
| report created | `200`, `report_id` | `done`, `success = 1` |
| no schema, unsupported schema, or no usable output | `200`, `report_error` | `failed`, `success = 0`, with the reason |
| rendering fails | `200`, `report_error` | `failed`, `success = 0`, with the reason |
| `report` service is down | `200`, `report_error` | **none**: only `report` writes to the database |
| `report` answers after the timeout | `200`, `report_error` | written by `report` anyway |
| Exa itself fails | `502`, as today | **none**, see open question 1 |
| invalid search request | `422`, as today | none: no search took place |

Only the `article_key_facts` schema has a report today, so every search without it leaves a `failed` record.
That is expected: the record keeps the response.

## API

`POST /search`: two fields are added, the rest is unchanged.

| field | type | note |
|---|---|---|
| `report_id` | integer or null | id of the created report |
| `report_error` | string or null | why there is no report; null when there is one |

```json
{ "request_id": "e99e…", "mode": "auto", "results": [], "output": {}, "extracted": {},
  "report_id": 12, "report_error": null }
```

## UI: Create query page

It follows the existing result box; no new component.

- **Report created:** the id joins the summary line, in the same style as `request_id`:
  `HTTP 200 · 4210 ms · 10 results · request_id e99e… · report_id 12`
- **No report:** the box stays green, because the search worked. A second line in amber, the colour the page
  already uses for hints, reads: `No report: the request has no outputSchema`.
- The JSON viewer shows both fields by itself.

The next PR replaces the plain id with a download button.

## Files

```
search/app/report_client.py        # REPORT_URL, build the body, call POST /reports, turn problems into a message
search/app/models.py               # SearchResponse: + report_id, report_error
search/app/main.py                 # call the report service after the search
search/tests/conftest.py           # a fake report service for every test: no network
search/tests/test_report_client.py, test_search_api.py (updated)
webapp/src/types/search.ts         # + the two fields
webapp/src/views/CreateQueryView.vue   # show the id or the reason
```

No new dependency: `httpx` is already one of `search`.

## Acceptance criteria

- `uv run pytest` passes in `search/`, with no call to Exa or to a real `report` service. Tests cover:
  - a successful report: `report_id` is set, `report_error` is null;
  - the body sent to `report`: the resolved schema, the unchanged response, without the two new fields;
  - a search without a schema still calls `report`;
  - `422`, `500`, service down, timeout and an unreadable answer: the search returns `200` with its results
    and a `report_error`;
  - when Exa fails, or the request is invalid, `report` is not called.
- `npm run build` passes in `webapp/`.
- **Manual, by the owner** (uses Exa credits), with `search` and `report` running:
  - a search with `article_key_facts` shows its `report_id` on the page, and
    `SELECT id, exa_request_id, status, success, failure_reason FROM reports ORDER BY id DESC LIMIT 1;`
    shows a new `done` record with the same `request_id`;
  - a search without a schema shows `No report: …`, and the same `SELECT` shows a new `failed` record;
  - with `report` stopped, a search still shows its results.

## Open questions

1. **Exa failures:** should a search that Exa itself rejects (`502`) also get a record? Proposed: no. There is
   no response to keep, and the page already shows the error. Recording it also needs a change in `report`,
   which today requires a response and has no way to receive Exa's error message.
