# 005 · report · Generate PDF from Exa response (parent)

- **Service:** `report` (Python 3.13, FastAPI, WeasyPrint)
- **Status:** Approved
- **Type:** parent PRD, no code of its own; one PR per sub-PRD
- **Depends on:** `004-report-persist-reports-in-repo-folder` (`REPORTS_DIR`)

## Goal

Turn an Exa search response into a styled PDF, stored under `REPORTS_DIR/{request-running-number}/`.

## Sub-PRDs, in order

| # | delivers | depends on |
|---|---|---|
| `005a-report-create-visual-style-template` | service scaffold, design tokens, stylesheet, chart helper, sample PDF | none |
| `005b-report-transform-exa-response-by-schema` | request + response -> transformation engine chosen by outputSchema -> a typed report model | `006-search-add-summary-to-article-facts` (coded after a) |
| `005c-report-compose-pdf-from-report-model` | report model -> HTML -> PDF (front page, findings, fact figures, request, appendix); `POST /reports` returns the PDF | a, b |
| `005d-report-save-report-records-in-sqlite` | `report-id`, SQLite database, PDF saved in `REPORTS_DIR`; `POST /reports` returns the id; endpoints to find and download a report | c |

005a, 005b, 005c and 006 are merged. 005d is approved and in progress.
The abstract storage interface is left out until a second backend is needed (see 005d).

The summary comes from Exa, through a `summary` field in the output schema (PRD 006), so `report` calls no LLM.

`search` calling the endpoint, and a webapp history view (past searches, newest first, with buttons to show the
request and response, open or download the report, and pick among several reports), are changes to other
services: they need their own PRDs after 005d. See "Later: history view" in 005c.

## Report id and database (proposal, built in 005d)

The final table and endpoints are in PRD 005d.

**SQLite**, through Python's built-in `sqlite3`: no server, no new dependency, one file to back up. It fits
because only the `report` service writes to it, at low volume. File: `REPORTS_DIR/reports.db`, next to the
report folders, so the existing mount persists it.

One table, `reports`:

| column | type | note |
|---|---|---|
| `id` | INTEGER PRIMARY KEY AUTOINCREMENT | the `report-id`; also the folder name, zero-padded: `000001/report.pdf` |
| `exa_request_id` | TEXT, indexed, may be null | link to the search: the response's `request_id`, e.g. `7d8a7fc6f1fc16eca0667c59b83c535f` |
| `title` | TEXT | as on the front page |
| `request_json` | TEXT | the full search request (query, mode, objective, …) |
| `response_json` | TEXT | the full response as received from `search`, uncut (every finding, even past the PDF's findings word budget), so a report can be rebuilt without paying Exa again |
| `status` | TEXT | `pending`, `done` or `failed` |
| `created_at` | TEXT | UTC, ISO 8601 |

- The database hands out the id, so two simultaneous reports cannot get the same number. This settles the
  running-number question left open in PRD 004.
- One search can have several reports, so `exa_request_id` is not unique.
- Endpoints: `POST /reports` returns the `report-id`; `GET /reports?exa_request_id=…` finds the reports of a
  search; `GET /reports/{id}/pdf` downloads one.
- Do not run the sandbox and prod `report` services on the same folder at once: SQLite file locking is not
  dependable across Docker Desktop's shared folders.

## Why styling is a sub-PR, and why it goes first

- It has no value alone: its only consumer is 005c. It shares this goal, so it is not a separate feature.
- It needs no Exa data, so it can be judged by eye with sample content, at no API cost.
- It proves the riskiest technical part early: WeasyPrint, native libraries and fonts in the Docker image.
- 005c then only fills in templates; layout debates do not mix with parsing bugs.

## Acceptance criteria

- All sub-PRs are merged and their tests pass.
- A search request and response sent to `report` produce a styled PDF in `REPORTS_DIR`, which can be found
  again from the Exa `request_id`.
