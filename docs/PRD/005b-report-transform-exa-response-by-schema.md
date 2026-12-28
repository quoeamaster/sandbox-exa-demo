# 005b · report · Transform Exa response by schema

- **Service:** `report` (Python 3.13)
- **Status:** Approved (2026-12-28)
- **Parent:** `005-report-generate-pdf-from-exa-response`
- **Depends on:** `006-search-add-summary-to-article-facts` (merged)
- **Type:** sub-PRD (one PR, 4 new source files, plus tests and fixtures)

## Goal

Answer "I have an outputSchema, how do I turn its response into a PDF report?" with a transformation
engine: Exa request + response in, typed **report model** out. The outputSchema decides which engine runs.
005c then renders the model without knowing any schema.

```
request + response -> find engine for request.output_schema -> engine.transform(request, response) -> Report -> (005c) PDF
```

## Scope

**In**
- Input models, the report model, the engine interface, the engine registry with a "supported?" check.
- One engine, for the `article_key_facts` shape.
- The report's content layout (below), because it defines what the model must hold.

**Out**
- HTML, PDF, logo, endpoint (005c); storage, `report-id`, database (005d).
- Calling an LLM: Exa writes the summary during the search (006).
- User-created schemas in the UI, a generic engine for any schema, plain-text (`"type": "text"`) schemas.
- Showing Exa's `confidence` values, charts from key figures (they are free text, not numbers).

## Report layout (rendered in 005c)

| # | section | content |
|---|---|---|
| 1 | **Front page** | Exa logo watermark, title (shortened `query`), report date, mode |
| 2 | **Summary and findings** | Exa's `summary` (about 500 words at most). If the response has none: one finding per article, up to 300 words (`MAX_REPORTED_FINDINGS_WORDS`), each ending with its source mark, e.g. `*1` |
| 3 | **Fact figures** | table: key figure, source mark. Below it the source list: `*1 = title, url` |
| 4 | **Search request** | `query` in full, `mode`, `objective`, `additional queries`, `system prompt`, `outputSchema` |
| 5 | **Appendix: raw response from EXA** | the response as indented JSON, small monospace text |

- Order: results first, then how they were obtained, then the raw evidence.
- Request fields that were not sent are left out. A section with no content is left out.

## What the two sample responses show

`docs/manual-test-attempts/`, as updated on 2026-12-28 with the `summary` field:

| | `1.json` (auto) | `2.json` (deep) | consequence |
|---|---|---|---|
| words in `summary` | 331 | 421 | both within 500 |
| paragraphs in `summary` | 5, split by blank lines | 1 | the text is kept as is; 005c turns blank lines into paragraphs |
| articles / key figures | 11 / 6 | 18 / 84 | the table must span pages (005a supports it) |
| articles without key figures | 6 | 0 | `key_figures` may be empty or missing |
| repeated article URLs | 1 | 0 | one source number per URL |
| articles missing from `results` | 0 | 8 | titles must also be looked up in `output.grounding` |
| articles with no title anywhere | 0 | 1 | fall back to the URL's domain |
| words in all `headline_fact`s | 272 | 660 | without a summary, deep would exceed 300 words: 8 of 18 findings fit |
| appendix length at 7pt | 10 pages | 17 pages | without `extracted`, which repeats `output.content` (11 and 20 with it) |

- Neither file holds the request (`query`, `objective`, …), so the report input must carry it.
- Both have a `summary`, so only the test fixtures cover the fallback to findings.
- Both have a `request_id`: it becomes `reports.exa_request_id` in the database (005d).

## Design

### Input

The caller (`search`) supplies both parts. This is the body of the generate-report endpoint, `POST /reports`,
built in 005c; the endpoint passes both to `build_report`, which passes both to `engine.transform`.

```json
{
  "request":  { "query": "…", "mode": "deep", "objective": null, "system_prompt": "…",
                "additional_queries": null, "schema_name": "article_key_facts", "output_schema": { } },
  "response": { "request_id": "…", "mode": "deep", "results": [], "output": { } }
}
```

- `response` is the body of `POST /search`, unchanged.
- `output_schema` is always the full JSON schema, even if the user picked a `schema_name`: the `report`
  service cannot see the schema repository in `search`. `search` fills it in when it calls `report`.

### Engine interface and registry

```python
class TransformationEngine(Protocol):
    name: str
    def supports(self, schema: dict[str, Any]) -> bool: ...
    def transform(self, request: ExaRequest, response: ExaResponse) -> ReportContent: ...

register(engine)            # a duplicate name raises ValueError
find_engine(schema)         # first registered engine that supports it, else None
is_supported(schema)        # bool
```

- An engine matches on the schema's **shape**, not its name. A future user-created schema has a name this
  service has never seen, but works at once if its shape is known. One engine can serve many schemas;
  each schema resolves to exactly one engine.
- `transform` gets the request too, so an engine can use the query, objective or schema. The
  `article_key_facts` engine does not need it yet.
- New schema shape = one new engine + one `register(...)` call. Nothing else changes.

### Report model

| type | fields |
|---|---|
| `Report` | `title`, `generated_at`, `request`, `content`, `raw_response` |
| `ReportContent` (from the engine) | `summary` (text or null), `findings`, `omitted_findings` (count), `figures`, `sources` |
| `Finding` | `text`, `source` (number) |
| `Figure` | `text`, `source` (number) |
| `Source` | `number`, `title`, `url` |

`build_report(request, response, generated_at)` picks the engine and fills in the parts that are the same
for every schema: title, date, request, raw response.

### Rules

- **Title:** the query with whitespace collapsed; if over 80 characters, cut at a word and end with `…`.
- **`article_key_facts` engine** supports an object schema with an `articles` array whose items have string
  `url` and `headline_fact` properties. `summary`, `key_figures` and extra
  properties are optional.
- It reads `output.content`, not `extracted`: user-created schemas will have no extractor.
- **Sources** are numbered from 1 in article order; the same URL keeps one number. Title: from `results`,
  else from `grounding`, else the URL's domain.
- **Summary:** `output.content.summary`, unchanged; blank or missing gives null. It is never cut, even if Exa
  goes over 500 words.
- **Findings** (always filled, shown when there is no summary): whole `headline_fact`s in Exa's order until the next one would pass 300 words
  (`MAX_REPORTED_FINDINGS_WORDS`; lowered from 500 for readability). The rest are
  counted in `omitted_findings`, so the report can say "5 more findings are in the appendix".
  This budget trims the PDF view only (`_within_word_limit_for_reporting`), not the data: the full response
  stays in `raw_response` and is stored uncut in the database (005d, `response_json`).
- **Figures:** every key figure of every article, including articles whose finding was omitted.
- An article without a URL or headline is skipped. Zero articles gives empty lists, not an error.
- **Errors:** `UnsupportedSchemaError` (no schema, or no engine for it) and `MissingOutputError` (`output` is
  null or not in the schema's shape). 005c maps them to HTTP codes.
- `raw_response` leaves out `extracted`.

### Files

```
report/app/models.py                    # input models + report model
report/app/engines/__init__.py          # interface, registry, registers the engines
report/app/engines/article_key_facts.py
report/app/transform.py                 # build_report, title; re-exports the errors
                                        # (defined in models.py, so engines can raise them without an import cycle)
report/tests/fixtures/                  # trimmed auto and deep samples, one with a summary
report/tests/test_*.py
```

`docs/manual-test-attempts/` is git-ignored, so tests use committed, trimmed copies with short made-up text.

## Acceptance criteria

- Both fixtures give a `Report` with the expected findings, figures, sources and title.
- Tests cover: with, without and blank `summary`, the findings word budget and omitted count, a repeated URL, a title found only in `grounding`,
  no key figures, zero articles, a long query, both errors.
- A schema with another name but the same shape is supported; a different shape and a text schema are not.
- A dummy engine registered in a test is found without changing other code.
- Run by hand on the two real samples (with a made-up request):

  | | summary | findings | omitted | figures | sources |
  |---|---|---|---|---|---|
  | `1.json` | 331 words | 11 | 0 | 6 | 10 |
  | `2.json` | 421 words | 8 | 10 | 84 | 18 |
- `uv run pytest` passes with no network access.
- A sample report model is generated from each real sample and persisted as JSON in the report
  repository (`REPORTS_DIR/005b-samples/`, i.e. `repo-reports/005b-samples/` on the host) for reference.

## Decisions

- **Request payload:** supplied by the caller and passed to `transform(request, response)`.
- **Summary:** written by Exa through the schema's `summary` field (006). No Claude or other LLM, no extra key.
- **`report-id` and database:** SQLite, in 005d; design in the parent PRD. The id is given when a report is
  saved, so the 005b model does not hold it.
- **Logo:** `docs/exa_logos/logo/svg/exa-logo-blue.svg` (the white one would not show on our off-white page).
  That folder is git-ignored, so 005c copies this one file into `report/app/assets/`.

## Open questions

- None.
