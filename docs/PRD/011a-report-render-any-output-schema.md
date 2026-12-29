# 011a · report · Render any output schema

- **Service:** `report` (Python 3.13)
- **Status:** Draft, waiting for approval
- **Parent:** `011-search-create-custom-output-schemas`
- **Type:** sub-PRD (one PR, about 7 source files, plus tests)

## Goal

Every search with an output schema gets a readable PDF. A new **generic engine** reads the schema and turns each
field of `output.content` into a report section, by fixed rules and without an LLM.

## Scope

**In**
- The generic engine, used when no specific engine matches.
- Generic sections in the report model and the PDF template.
- A stricter match for the `article_key_facts` engine.

**Out**
- Searches without a schema: they still get no report.
- Choosing the layout per schema, and hiding or reordering fields.
- Marking which source supports which field (Exa's `grounding`), beyond listing the sources.

## Requirements

### Choosing the engine

1. If a specific engine matches the schema's shape, it is used. If none matches, the generic engine is: it is
   registered last, and the registry takes the first match. It supports every object schema with at least
   one property, and `"type": "text"` schemas.
2. The `article_key_facts` engine matches only its exact fields: top level `articles` and optionally `summary`
   (string); per article `url`, `headline_fact` and optionally `key_figures` (list of strings). Any other field, or
   another type, sends the schema to the generic engine. This reverses the 005b rule that extra properties are accepted.

### From field to section

3. Sections follow the field order of the schema:

   | field in the schema | in the report |
   |---|---|
   | top-level `summary` (string) | the existing **Summary** section, always first |
   | other top-level strings, numbers, booleans | together in one **Overview** section, as label and value |
   | object | a section with its fields as label and value |
   | list of strings, numbers or booleans | a section with a bulleted list |
   | list of objects, up to 4 columns | a section with a table, one row per item |
   | list of objects, more than 4 columns | a section with one block per item, fields as label and value |
   | `"type": "text"` schema | the whole text as **Summary** |

   URL-only columns (rule 6) do not count towards the 4.
4. Labels come from the field names: `headline_fact` becomes `Headline fact`.
5. Values: booleans as `Yes` / `No`; a list inside a table cell or block, one entry per line; anything
   unexpected as compact JSON, so nothing makes the report fail.
6. **Sources:** a value that is an `http(s)` URL is replaced by its source mark, e.g. `*1`, and listed under
   **Sources**. The same URL keeps one number. Sources that Exa cites in `grounding` but that are not in the content
   follow at the end, without a mark. Titles are found as in 005b.
7. Missing or blank values: `–` in a table, left out elsewhere. A section without any value is left out.
8. Content fields that are not in the schema are not shown as sections; they are in the appendix.

### Example

Schema: `verdict` (string), `companies` (list of `name`, `url`, `funding`, `founders` (list of strings)).

```
Overview     VERDICT  The market is consolidating.

Companies    Name   | Url | Funding | Founders
             Acme   | *1  | $12M    | A. Doe
                                      B. Roe
             Globex | *2  | –       | C. Poe

Sources      *1 Acme raises $12M  https://acme.example/news
             *2 globex.example    https://globex.example/
```

### Report model and errors

9. `ReportContent` gets `sections`: a list of typed sections (label-value, list, table, blocks). It is empty for
   `article_key_facts`, whose report looks as it does today, with one exception: if it has sources but no key
   figures, the heading `Fact figures` becomes `Sources`.
10. `MissingOutputError` if the output is missing, or is not an object (object schema) or a text (text schema).
    `UnsupportedSchemaError` remains for a request without a schema, or a malformed one.
    An output that is valid but empty gives a report without result sections.

The front page, search request and appendix stay the same. The API and the database do not change.

## Files

```
report/app/engines/generic.py             # new: the engine
report/app/engines/common.py              # new: text, title and source helpers, moved from article_key_facts.py
report/app/engines/article_key_facts.py   # stricter supports()
report/app/engines/__init__.py            # registers the engine last
report/app/models.py                      # + sections
report/app/compose.py                     # passes sections to the template
report/app/assets/report.html, report.css # renders them
report/tests/                             # new and updated tests, one new fixture
```

No new dependency.

## Acceptance criteria

- `uv run pytest` passes in `report/`, with no network access. Tests cover:
  - every row of the table in rule 3, and both sides of the 4-column limit;
  - labels, booleans, missing values, empty sections, unexpected types;
  - sources: a repeated URL, titles from `results` and `grounding`, a cited source that is not in the content;
  - `article_key_facts` still uses its own engine; a copy with an extra top-level or article field uses the generic one,
    and the extra field is in the HTML;
  - a text schema; missing output; no schema;
  - HTML in Exa's values is escaped;
  - `POST /reports` with a custom schema answers `201` and saves a PDF.
- Existing tests that expect custom or text schemas to be rejected, or extra fields to be ignored, are changed
  to the new rules.
- **Manual, by the owner:** I render sample PDFs from made-up responses into `REPORTS_DIR/011a-samples/`, one
  with a table, one with blocks and one from a text schema. The owner checks the layout. No Exa credits needed.

## Open questions

- None.
