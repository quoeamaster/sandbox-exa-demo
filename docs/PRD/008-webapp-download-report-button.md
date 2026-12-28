# 008 · webapp · Download report button

- **Service:** `webapp` (Vue 3, Tailwind CSS v4), plus one pass-through endpoint in `search`
- **Status:** Draft, waiting for approval
- **Type:** single PRD (one PR, 7 files in `webapp`, 2 source files in `search`, plus tests)
- **Depends on:** `007-search-create-report-after-search` (merged)

## Goal

When a search has produced a report, the Create query page offers a **Download report** button next to the
result summary. Clicking it downloads the PDF. The `report_id` stays visible exactly as today.

The browser cannot reach `report`, which is internal, so `search` passes the PDF through:

```
webapp -> GET /reports/12/pdf (search) -> GET {REPORT_URL}/reports/12/pdf (report) -> PDF
```

## Scope

**In**
- A download button with an icon, shown only when there is a report.
- `GET /reports/{report_id}/pdf` in `search`.
- Reusable Tailwind classes in `@layer components`, replacing the `label` and `field` constants of
  `CreateQueryView.vue`.

**Out**
- Any change to the `report` service: its download endpoint already exists (PRD 005d).
- Passing the report list (`GET /reports`) through `search`, and the history view (later PR).
- Previewing the PDF in the page, and creating a failed report again.
- Restyling other components (`JsonViewer`, `AppMenuBar`).

## Requirements

### Button

1. **When it is shown:** only if the search succeeded and `report_id` is not null. The cases of PRD 007:

   | case | page shows | button |
   |---|---|---|
   | report created | summary with `report_id` | **yes** |
   | no schema, unsupported schema, or no usable output | `No report: …` | no |
   | rendering failed | `No report: …` | no |
   | `report` is down or too slow | `No report: …` | no |
   | search failed (`422`, `502`, `503`, unreachable) | red box with the error | no |

2. **Look:** the lucide `Download` icon, then the label `Download report`, on its own line under the summary
   in the green box. The summary line does not change.
3. **While downloading:** the button is disabled and shows a spinner and `Downloading…`, like the Search button.
4. **On success:** the browser saves the PDF under the name `report` gives it, e.g. `report-000012.pdf`.
   The user stays on the page, and can download again.
5. **On failure:** a red line under the button gives the reason, e.g.
   `Download failed: the PDF of report 12 is no longer on disk`. The search results stay, the button can be
   clicked again, and a new attempt or a new search clears the message.

The PDF is fetched by script instead of through a plain link: with a link, a failed download would give the
user an error page or a broken file instead of a message.

### Reusable Tailwind classes

6. `src/style.css` gets these classes, written with `@apply` inside `@layer components`:

   | class | replaces / used by |
   |---|---|
   | `form-field` | the `field` constant |
   | `form-label` | the `label` constant |
   | `btn` | the shape shared by both buttons: icon and label, spacing, disabled state |
   | `btn-primary` | the colours of the Search button |
   | `btn-secondary` | the colours of the Download button: white with a border |

   Used as `class="form-field"` and `class="btn btn-primary"`. The `form-` prefix avoids names as general as
   `.label`, because these classes are global.
7. Both constants and their `[todo]` comment are removed from `CreateQueryView.vue`. The form looks the same
   as before. Utilities still win over these classes, so `class="form-label mb-0"` works.

## API

### `search`: `GET /reports/{report_id}/pdf` (new)

| case | answer |
|---|---|
| PDF found | `200`, `application/pdf`, with the `Content-Disposition` header of `report` |
| unknown report, report without a PDF, file no longer on disk | `404`, with the `detail` of `report` |
| `report_id` is not an integer | `422` |
| `report` is down, does not answer within 10 s, or answers anything else | `502`, with a readable `detail` |

It works without `EXA_API_KEY`: it never calls Exa.

In dev, the Vite proxy (`API_PATHS`) also covers `/reports/…`. A later history page therefore needs another
path, e.g. `/history`.

## Files

```
webapp/src/components/DownloadReportButton.vue  # new: button, download state, error line
webapp/src/api/reports.ts                       # new: get a report's PDF
webapp/src/api/client.ts                        # + file download, sharing the error handling of requestJson
webapp/src/views/CreateQueryView.vue            # show the button, use the new classes
webapp/src/style.css                            # + @layer components
webapp/vite.config.ts                           # proxy /reports
webapp/README.md                                # proxied paths, the reusable classes
search/app/main.py                              # + GET /reports/{report_id}/pdf
search/app/report_client.py                     # + fetch a PDF from report
search/tests/conftest.py, test_report_client.py (updated), test_reports_api.py (new)
```

No new dependency.

## Acceptance criteria

- `uv run pytest` passes in `search/`, with no call to Exa or to a real `report` service. Tests cover:
  - a found PDF: same bytes, content type and file name;
  - `404`: the `detail` of `report` is passed on;
  - `report` down, timeout, `500`: `502` with a readable `detail`;
  - an id that is not an integer: `422`, and `report` is not called;
  - the endpoint works without `EXA_API_KEY`.
- `npm run build` passes in `webapp/`.
- `CreateQueryView.vue` no longer has the `field` and `label` constants.
- **Manual, by the owner** (the searches use Exa credits), with `search` and `report` running:
  - a search with `article_key_facts` shows the `report_id` and the button; clicking it saves a PDF that opens;
  - a search without a schema shows `No report: …` and no button;
  - with `report` stopped after a successful search, clicking the button shows `Download failed: …` and the
    results stay; with `report` started again, clicking it once more works;
  - the form looks the same as before.

## Open questions

- None. Please check two choices: the class names (requirement 6), and the button's place on its own line
  under the summary (requirement 2).
