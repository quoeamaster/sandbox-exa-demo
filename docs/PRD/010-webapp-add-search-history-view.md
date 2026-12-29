# 010 · webapp · Add search history view

- **Service:** `webapp` (Vue 3, Tailwind CSS v4), plus read-only endpoints in `report` and `search`
- **Status:** Draft, waiting for approval
- **Type:** single PRD (one PR: about 6 source files in `webapp`, 2 in `search`, 2 in `report`, plus tests and READMEs)
- **Depends on:** `005d` (records in SQLite), `007` (every search is recorded), `008` (download button), all merged

## Goal

A **History** page lists past searches, newest first, with a filter on the query text. For each one
the user sees whether it succeeded, can download its PDF report, and can look at everything stored about it in SQLite. Nothing on the page calls Exa.

The database belongs to `report`, which is internal, so the browser reaches it the same way as the PDFs:

```
webapp -> GET /reports      (search) -> GET {REPORT_URL}/reports      (report) -> reports.db
webapp -> GET /reports/12   (search) -> GET {REPORT_URL}/reports/12   (report) -> reports.db
```

## Scope

**In**
- A `/history` page with a menu entry, listing the latest 100 searches.
- A filter bar above the list, matching the query text.
- Per search: query, date, status icon, report button, source button.
- A popup showing the stored record as a table.
- The two read endpoints above.

**Out**
- Paging, and deleting records.
- Filtering by anything but the query (date, status, …), and finding searches older than the latest 100.
- Running an old search again, or creating a missing report again.
- Previewing the PDF in the browser: the button downloads it, as on the Create query page.
- Any change to the database table. Existing records appear in the list as they are.

## Requirements

### List

1. Route `/history`, menu entry **History** after "Create query". (`/reports` is already an API path.)
2. Newest first: by `created_at`, then by id for searches of the same second.
3. One row per record:

   | column | content |
   |---|---|
   | **Query** | the query, capped at 200 characters and then ending with `…`; below it, small and grey, the date and time in the browser's time zone |
   | **Status** | green tick if the database column `success` is 1, red cross if it is 0. Icon only, with a tooltip and a label for screen readers |
   | **Report** | download icon button if there is a PDF, otherwise `–` with the reason as a tooltip |
   | **Source** | icon button that opens the popup |

4. **Status is the database column `success`**, which is 1 only when a PDF report was created. A search that Exa
   answered but that has no report, e.g. one without an output schema, therefore gets a cross; the tooltip says why.

   | case | `success` | status | report |
   |---|---|---|---|
   | search and report succeeded | 1 | tick | download button |
   | search succeeded, no report (no schema, rendering failed, …) | 0 | cross, tooltip: `failure_reason` | `–`, same tooltip |
   | report still `pending` | 0 | cross, tooltip: `The report is not finished` | `–`, same tooltip |
   | search failed at Exa | 0 | cross, tooltip: `failure_reason` | `–`, same tooltip |

5. The list is loaded each time the page is opened. It has a loading state, an empty state
   (`No searches yet`), and on failure a red box with the reason and a **Retry** button.
   With 100 rows, a line below the list says that only the latest 100 are shown.
6. A failed download shows its reason in that row, e.g. `Download failed: the PDF of report 12 is no longer on disk`.

### Filter bar

7. A text field above the list, with a search icon, a placeholder and a clear button. The list is filtered while
   typing; an empty field shows everything.
8. A row is shown if its query contains the phrase as typed, ignoring upper and lower case. A comma separates
   several phrases, and the query must contain **at least one** of them. Spaces around a phrase and empty phrases
   are ignored.
   - **Label**, always visible with the field: `Filter by query · separate phrases with a comma`.
   - **Help icon** next to the label: a click opens or closes a panel under the field, closed at first. It shows:

     | you type | you get |
     |---|---|
     | `eu fine` | searches containing exactly `eu fine` |
     | `eu fine, ai` | searches containing either `eu fine` or `ai` |

     Below the examples: `Upper and lower case make no difference. A phrase is also found inside longer words:
     ai also finds "email".`
9. The full query is matched, not only the 200 characters shown.
10. The filter works in the browser on the loaded searches (the latest 100), so it needs no request.
11. While filtering, the number of matches is shown, e.g. `3 of 42 searches`. Without a match, the list says
    `No search matches this filter`.

### Source popup

12. A modal with a two-column table: field name on the left, stored value on the right. It shows every column of
    the record, in database order and under its database name (`id`, `exa_request_id`, `title`, `status`, …).
13. `request_json` and `response_json` are shown as indented JSON in a scrollable box with a copy button (the
    existing `JsonViewer`). Empty values are shown as `null`. All other values are shown as stored, so
    `created_at` is in UTC here.
14. The record is loaded when the popup opens, because a response is around 30 to 70 KB. The popup has its own
    loading and error state.
15. It closes with its close button, with Esc, and with a click outside it. It uses the browser's `<dialog>`
    element, so no new dependency is needed.

### Why 200 characters

200 fits: it is about two lines at the page's width, and enough to tell similar prompts apart. The stored
`title` (80 characters) would be too short for that. The full query, up to 2000 characters, is in the popup.

## API

### `report`

- `GET /reports` (exists): each entry also gets `query` (full text, from `request_json`); `success` is already there.
  New optional parameter `limit` (1 to 500); without it, all records, as today.
- `GET /reports/{report_id}` (new): the full record, all columns as stored. `404` if the id is unknown.

### `search`

| endpoint | answers |
|---|---|
| `GET /reports` (new) | `200` with the latest 100 entries of `report` |
| `GET /reports/{report_id}` (new) | `200` with the record; `404` with the `detail` of `report`; `422` if the id is not an integer |

Both answer `502` with a readable `detail` if `report` is down, does not answer within 10 s, or answers anything
else. Both work without `EXA_API_KEY`. The Vite proxy already covers these paths.

## Files

```
webapp/src/views/HistoryView.vue                # new: the filter bar and the list
webapp/src/components/RecordSourceDialog.vue    # new: the popup
webapp/src/components/DownloadReportButton.vue  # + icon-only variant
webapp/src/api/reports.ts                       # + list and single record
webapp/src/types/reports.ts                     # new
webapp/src/router/index.ts                      # + /history
search/app/main.py, report_client.py            # + the two pass-through endpoints
report/app/main.py, database.py                 # + query, limit; the single record
search/tests/, report/tests/                    # updated
webapp/README.md, search/README.md              # where they list routes and endpoints
```

No new dependency.

## Acceptance criteria

- `uv run pytest` passes in `report/` and `search/`, with no call to Exa. Tests cover:
  - `report`: order, `limit`, `query`, the full record, an unknown id;
  - `search`: both endpoints pass the data on; `404`, `422`, and `502` for `report` down, too slow, or answering `500`;
    both work without `EXA_API_KEY`.
- `npm run build` passes in `webapp/`.
- **Manual, by the owner**, with `search` and `report` running. The existing records are enough for most of it:
  - History lists the earlier searches, newest first, with local date and time;
  - a search with a report: tick, and the button saves a PDF that opens;
  - a search without a schema: cross, `–`, and the reason as a tooltip;
  - the filter: one phrase in different upper and lower case, two phrases with a comma (rows matching either one are shown),
    a phrase without a match, and the clear button;
  - the help icon opens and closes the panel with the examples;
  - a search that failed at Exa: cross, `–`, and Exa's error as a tooltip. To create one without using credits, start `search` with a wrong
    key (`EXA_API_KEY=wrong uv run uvicorn app.main:app --port 8000`) and search once;
  - a query over 200 characters is cut with `…`, and is complete in the popup. The search with the wrong key
    can be used for this too;
  - the popup shows all fields and both JSON values, and closes in all three ways;
  - with `report` stopped, the page shows the red box; after starting it again, **Retry** works;
  - reloading the browser on `/history` stays on the page.

## Known limitation

A search made while `report` is down is not recorded (PRD 007), so it does not appear in the history.

## Decisions

Owner's answers, 2026-12-29:

- The status icon follows the database column `success` (1 = tick, 0 = cross), not whether Exa answered.
- The latest 100 searches are enough for now, without paging.
- A filter bar on the query text is added, ignoring upper and lower case.
- Phrases are separated by commas, and matching any one of them is enough. A label and a help panel with
  examples explain this.

## Open questions

- None.
