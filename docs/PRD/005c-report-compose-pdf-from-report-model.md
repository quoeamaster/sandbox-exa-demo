# 005c · report · Compose PDF from report model

- **Service:** `report` (Python 3.13, FastAPI, WeasyPrint)
- **Status:** Draft, awaiting approval
- **Parent:** `005-report-generate-pdf-from-exa-response`
- **Depends on:** `005a-report-create-visual-style-template`, `005b-report-transform-exa-response-by-schema` (both merged)
- **Type:** sub-PRD (one PR, ~8 source files, plus tests, one font, one logo file)

## Goal

Turn the 005b `Report` model into a styled PDF. The report is composed as **HTML** (Jinja2 template +
the 005a stylesheet) and delivered as **PDF** (WeasyPrint). Expose it as `POST /reports`.

```
POST /reports {request, response} -> build_report (005b) -> Report -> HTML (template) -> PDF bytes
```

## Scope

**In**
- The report template with the five sections from 005b, and three front-page designs to choose from (below).
- The Exa logo mark in `report/app/assets/`.
- `POST /reports`, returning the PDF.
- A sample command, and sample reports in `repo-reports/005c-samples/` for review by eye.

**Out**
- Storage, `report-id`, SQLite, the find and download endpoints (005d).
- `search` calling `report`, and the webapp history view (separate PRDs, after 005d; see "Later" below).
- Charts from key figures, Exa `confidence` values, a table of contents, CJK fonts, an HTML output endpoint.

## Report layout

As fixed in 005b; A4, the 005a style.

| # | section | content |
|---|---|---|
| 1 | **Front page** | one of the three designs below; no page number |
| 2 | **Summary and findings** | `summary`, one paragraph per blank-line-separated block. If null: the findings, each ending with its source mark (`*1`, superscript), then "N more findings are in the appendix" when `omitted_findings > 0` |
| 3 | **Fact figures** | table: key figure, source mark; the header repeats on each page. Below it the source list: `*1  title`, with the URL as a link on the next line |
| 4 | **Search request** | key/value list: query (in full), mode, objective, additional queries (one per line), system prompt; `outputSchema` as indented JSON |
| 5 | **Appendix: raw response from Exa** | `raw_response` as indented JSON, 7pt monospace, long lines wrapped |

- Each of sections 2 to 5 starts on a new page, with an eyebrow label and an h2.
- A section with no content is left out (e.g. no figures and no sources leaves out section 3).
  Request fields that were not sent are left out.
- All text is escaped by Jinja2; nothing from Exa is rendered as HTML.

## Front page: three designs

Every design shows: the Exa mark, "Findings report", the title (the shortened query), the report date,
the mode. Only `.front` changes; the rest of the report is the same.

**A. Mimic `repo-reports/x/sample-at-report.pdf`**
- A full-height `accent` strip on the left edge (our coral; the mark itself stays Exa blue).
- Top left: the Exa mark (about 24pt high) + "Findings report", in place of logo + company name.
- About a third down: eyebrow `EXA {MODE} SEARCH`, title (h1), then a short `accent` rule and the date.
- Bottom right: the mark enlarged (about 260pt), in Exa blue, cropped by the page's right and bottom edges, as in
  the sample. Exa's mark is a prism, not a round shape, so the crop may look worse: the samples
  will show it.

**B. Centred watermark (our 005b discussion, my layout)**
- No strip. Top left: the small mark + "Findings report"; top right: the date.
- The mark, about 70% of the page width, centred, at about 6% opacity, behind the text.
- Title block in the vertical middle: eyebrow, h1, then one metadata line: `date · mode · N sources`.

**C. Editorial band (my own)**
- The top 40% of the page is a `plum` band: the mark and "Findings report" in `paper`.
- The enlarged mark bleeds off the band's right edge, at about 10% opacity.
- Below the band: title (h1, larger) and a two-column metadata grid: date, mode, sources, findings, key figures.

The owner picks one after reviewing the samples. The other two are then removed in this same PR,
and this PRD is updated with the choice.

**Logo:** the mark only (the prism, the left path of `exa-logo-blue.svg`, viewBox `0 0 214 204`), saved as
`report/app/assets/exa-mark.svg`. The word "exa" is left out: "Findings report" stands in its place.

## API

`POST /reports`

- Body: `{ "request": ExaRequest, "response": ExaResponse }` (005b).
- `200`, `Content-Type: application/pdf`, `Content-Disposition: attachment; filename="report.pdf"`, the PDF bytes.
- `422` with a `detail` message for `UnsupportedSchemaError` and `MissingOutputError`; FastAPI's own `422`
  for a malformed body.
- Nothing is written to disk: saving the PDF and returning a `report_id` come in 005d.

## Files

```
report/app/main.py                 # + POST /reports
report/app/compose.py              # Report -> template context (paragraphs, JSON text, request rows) -> PDF
report/app/render.py               # + render_html, shared by render_pdf and the sample command
report/app/sample_report.py        # uv run python -m app.sample_report <request.json> <response.json> <out-dir>
report/app/assets/report.html      # the report template
report/app/assets/front_{a,b,c}.html   # the three front pages (two removed after the choice)
report/app/assets/report.css       # + front page, source marks, key/value list, appendix
report/app/assets/exa-mark.svg
report/app/assets/fonts/NotoSansMono.ttf + NotoSansMono-OFL.txt   # appendix font, bundled like 005a's
report/tests/test_compose.py, test_reports_api.py
```

## Sample reports

`repo-reports/005c-samples/` (on the host). Each is written as `.pdf` and `.html`:

| input | files | shows |
|---|---|---|
| `docs/manual-test-attempts/1.json` + a made-up request | `1-a`, `1-b`, `1-c` | auto, summary in 5 paragraphs |
| `docs/manual-test-attempts/2.json` + a made-up request | `2-a`, `2-b`, `2-c` | deep, 84 figures across pages |
| test fixture without a summary | `fallback-a` | findings instead of summary, omitted count |

## Acceptance criteria

- `uv run pytest` passes with no network access. Tests cover:
  - the endpoint returns a valid PDF (`%PDF` header, `application/pdf`); both errors give `422`;
  - with a summary: its paragraphs are in the HTML, the findings are not;
  - without a summary: the findings with their source marks, and the "N more findings" line;
  - empty figures and sources leave out section 3; unsent request fields are not shown;
  - text with `<script>` from Exa is escaped;
  - the PDF embeds the three fonts; the front page has no page number.
- The samples above exist, and the owner approves the look and picks a front page.

## Later: history view (separate PRDs, after 005d)

Noted here so 005d's data model supports it; not built in 005c.

- **webapp:** a new view listing past searches, newest first. Per search:
  1. **Show request and response:** the stored `request_json` / `response_json`.
  2. **Open report:** shows or downloads the search's report.
  3. **All reports** (only when a search has more than one): a modal lists them by date; the user
     picks one to show or download. Several reports per search come from re-rendering a stored response,
     e.g. after a template change (no new Exa cost).
- **search:** calls `POST /reports` after a search, and proxies the list and download endpoints
  (`report` is internal).
- **Open point for those PRDs:** a search whose report failed, or was never made, is not in `reports.db`.
  If the view must list *every* search, `search` needs its own search history, or every search must
  create a report record (`status = failed` counts).

## Decisions

- Composed as HTML, delivered as PDF; the sample command also writes the HTML for inspection.
- `POST /reports` returns the PDF in 005c; 005d changes it to save and return `{ "report_id": … }`.
- The 005a `sample.html` / `sample.py` stay as the style showcase.
- Appendix font: Noto Sans Mono, bundled (OFL), not the Docker image's DejaVu, so sandbox and prod match.
- **Logo colour:** Exa's original blue `#1018EB` everywhere, small mark and large watermark alike (the
  watermark at low opacity in B and C, as designed). Not recoloured to our palette; revisit after the samples.

## Open questions

- None.
