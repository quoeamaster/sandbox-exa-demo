# 005d · report · Save report records in SQLite

- **Service:** `report` (Python 3.13, FastAPI, built-in `sqlite3`)
- **Status:** Approved (2026-12-28)
- **Parent:** `005-report-generate-pdf-from-exa-response`
- **Depends on:** `004-report-persist-reports-in-repo-folder`, `005c-report-compose-pdf-from-report-model` (both merged)
- **Type:** sub-PRD (one PR, ~3 source files, plus tests and docs)

## Goal

Keep every generated report: its PDF on disk, and a record in a SQLite table linking it to the Exa search
it came from (`request_id`). Both live in the report repository, so they survive container restarts and
can be read on the host at any time. Reports can be found by `request_id` and downloaded over the API.

```
POST /reports -> insert record (pending) -> build + compose PDF -> save PDF -> record done -> { report_id }
                                                   \-> on error: record failed
GET  /reports?exa_request_id=…   -> the reports of a search
GET  /reports/{report_id}/pdf    -> the PDF
```

## Scope

**In**
- The database `REPORTS_DIR/reports.db` and its `reports` table, created by the service.
- `POST /reports` saves the PDF and its record, and returns the `report_id`.
- `GET /reports` finds reports; `GET /reports/{report_id}/pdf` downloads one.
- How to read the database from the host with the `sqlite3` CLI (`docker/README.md`).

**Out**
- The abstract storage interface (Google Drive, …): see Decisions.
- An endpoint returning the stored request and response JSON, and paging: with the history view's PRDs.
- `search` calling `report`, and the webapp history view (separate PRDs).
- Re-rendering a stored response, retention / clean-up, a schema migration tool.

## Where the files are

```
repo-reports/            <- host (REPORTS_HOST_DIR) = /reports in the container (REPORTS_DIR)
  reports.db
  000001/report.pdf      <- folder name = report id, zero-padded to 6 digits
  000002/report.pdf
```

`.gitignore` already covers everything in `repo-reports/` except `.gitkeep`: the database stays local.

## Table `reports`

| column | type | note |
|---|---|---|
| `id` | INTEGER PRIMARY KEY AUTOINCREMENT | the `report_id` |
| `exa_request_id` | TEXT, indexed, may be null | the response's `request_id`; not unique: one search can have several reports |
| `title` | TEXT NOT NULL | as on the front page |
| `status` | TEXT NOT NULL | `pending`, `done` or `failed` |
| `success` | INTEGER NOT NULL, default 0 | boolean (SQLite has no boolean type): `1` only when `status` is `done`, otherwise `0`; enforced by `CHECK (success = (status = 'done'))` |
| `failure_reason` | TEXT, may be null | why it failed; null when it did not |
| `pdf_path` | TEXT, may be null | relative to `REPORTS_DIR`, e.g. `000001/report.pdf`; set when `done` |
| `request_json` | TEXT NOT NULL | the search request |
| `response_json` | TEXT NOT NULL | the full response, uncut, so a report can be rebuilt without paying Exa again |
| `created_at` | TEXT NOT NULL | UTC, ISO 8601 |

`success`, `failure_reason` and `pdf_path` are new compared with the proposal in PRD 005.

## Requirements

1. **Creation:** at service start, create the database, table and index if missing (`IF NOT EXISTS`).
   Existing data is never dropped. If `REPORTS_DIR` is not writable, the service fails to start with a clear error.
2. **Order:** insert the record as `pending` first, which gives the id; then write the PDF; then set `done` and `success = 1`.
3. **Failures:** any error after the insert sets `failed` and `failure_reason` (`success` stays `0`). This includes the two `422` cases below:
   the search was already paid for, so its response is kept. A malformed body creates no record.
4. **No overwriting:** if the folder for an id already exists (e.g. `reports.db` was deleted but the
   folders were not), the report fails instead of replacing the old PDF.
5. **Journal mode:** SQLite's default (rollback journal), not WAL. WAL needs shared memory, which does not work
   dependably across Docker's shared folders.
6. **Permissions:** the database, folders and PDFs are created group/world-writable, so on Linux the host
   user can manage files made by the prod container (uid 10001), as announced in PRD 004.
7. All SQL values are passed as parameters, never formatted into the statement.

## API

### `POST /reports`

Same body as 005c.

- `201`: `{ "report_id": 1 }`. **Changed:** 005c returned the PDF itself. Nothing calls this endpoint yet.
- `422`: as in 005c.
- `500`: rendering or saving failed.

### `GET /reports?exa_request_id=…`

Lists reports, newest first, failed ones included. Without `exa_request_id` it lists all reports.

- `200`: a list, empty if nothing matches. The request and response JSON are left out, as they are large.

```json
[{ "report_id": 1, "exa_request_id": "7d8a…", "title": "…", "status": "done", "success": true,
   "failure_reason": null, "created_at": "2026-12-28T07:00:00Z" }]
```

### `GET /reports/{report_id}/pdf`

- `200`: `application/pdf`, as an attachment named `report-000001.pdf`.
- `404` with a `detail` message: unknown id, the report has no PDF (`pending` or `failed`), or its file is
  no longer on disk.

## Reading the database on the host

From the project root (macOS includes `sqlite3`; on Debian/Ubuntu: `apt install sqlite3`):

```bash
sqlite3 -readonly repo-reports/reports.db ".schema reports"
sqlite3 -readonly -header -column repo-reports/reports.db \
  "SELECT id, exa_request_id, status, success, failure_reason, pdf_path, created_at FROM reports ORDER BY id DESC;"
```

Use `-readonly`: file locks are not dependable between the host and a container on Docker Desktop, so only
the service should write. For the same reason, do not run the sandbox and prod `report` services at the same time.

## Files

```
report/app/database.py             # create the table; insert, mark done, mark failed, find
report/app/storage.py              # REPORTS_DIR (default /reports), report folder, write and locate the PDF
report/app/main.py                 # create the database at start; POST /reports saves and returns the id; the two GET endpoints
report/tests/conftest.py           # every test uses a temporary REPORTS_DIR, never the real /reports
report/tests/test_database.py, test_storage.py, test_reports_api.py (updated)
docker/README.md                   # reading the database on the host
compose.yaml                       # comment only: "No database" is no longer true
```

No new dependency.

## Acceptance criteria

- `uv run pytest` passes with no network access and writes nothing to the real `/reports`. Tests cover:
  - the table and index are created at start; a restart keeps existing records;
  - a successful report: `201`, the PDF file exists, the record is `done` with `success = 1` and the right `exa_request_id`,
    request and response;
  - two reports of the same search get two ids;
  - a missing `request_id` is stored as null;
  - both `422` cases and a rendering error leave a `failed` record with `success = 0` and its `failure_reason`;
  - find: by `request_id`, without a filter, newest first, no match gives an empty list;
  - download: returns the saved PDF; `404` for an unknown id, a failed report and a missing file;
  - an existing report folder is not overwritten.
- **Manual, by the owner:** after starting the service, `.schema reports` on the host shows the table. After
  one `POST /reports` with a saved response from `docs/manual-test-attempts/` (no Exa cost), the `SELECT`
  above shows the record, `GET /reports/{report_id}/pdf` downloads the PDF, and both still work after a container restart.
- `git status` does not show `reports.db` or the report folders.

## Decisions

Owner's answers, 2026-12-28:

- **Find and download** are part of this PR, not a separate 005e.
- **Failed reports** keep a record, with two more columns: `success` (required) and `failure_reason` (optional).

Following from these:

- `failure_reason` replaces the `error` column of the first draft: both held the same text.
- `status` stays next to `success`, to tell a report still in progress from a failed one. A `CHECK` in the
  table keeps the two consistent.
- The abstract storage interface waits until a second backend (e.g. Google Drive) is needed. File access is
  kept in `storage.py`, so it can be added there.

## Open questions

- None.
