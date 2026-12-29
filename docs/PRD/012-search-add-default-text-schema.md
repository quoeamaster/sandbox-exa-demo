# 012 · search · Add a default text schema

- **Services:** `search` (the schema) and `webapp` (preselects it)
- **Status:** Approved (2026-12-29)
- **Type:** single PRD (one small PR: 1 source file in `search`, 3 in `webapp`, plus tests)
- **Depends on:** `011` (custom output schemas), merged

## Goal

A search gives a readable PDF without the user having to know about output schemas.

Today no schema is selected at first. Exa then returns only links and highlights, so the search ends with
`No report: the request has no outputSchema`. That was decided in 007, but it looks like an error.

## Scope

**In**
- A second built-in schema, `text_briefing`: Exa writes one text, which becomes the summary of the report.
- The webapp selects it by default. `None (results only)` stays available.
- A short note next to **Search** when no schema is selected.

**Out**
- Reports for searches without a schema: they still get none, and History still shows a cross for them.
- Changing `POST /search`: a request without a schema is still sent to Exa without one, so API callers see no change.
- Remembering the last picked schema after a page reload, or letting the user choose another default.
- `report`: its generic engine already renders text schemas (011a).

## Requirements

### Schema (`search`)

1. A new entry in the built-in repository, without an extractor:

   | field | value |
   |---|---|
   | `name` | `text_briefing` |
   | `description` | `A written briefing on the query, as plain text.` |
   | `recommended_mode` | `auto` |

   ```json
   {
     "type": "text",
     "description": "A research briefing in plain prose without markdown, at most 500 words, in short paragraphs. Start with a two-sentence conclusion, then describe the main developments in order of importance with dates and figures, and end with the open questions."
   }
   ```

2. Like every built-in schema it is listed by `GET /schemas` with `"id": null`, is used through `schema_name`, and can
   be copied but not edited or deleted.

### Default selection (`webapp`)

3. When the schema list has loaded for the first time, `text_briefing` is selected. The name is a constant in the
   webapp. If the list has no such schema, `None` is selected, as today.
4. A choice made by the user, including `None`, is kept while moving between the pages. A page reload starts with
   the default again.
5. If the selected schema is no longer in the list, e.g. after **Delete**, the default is selected instead of `None`.
   This changes rule 12 of 011c.
6. The default does not count in the `… set` badge of **Optional parameters**, and that section stays closed at
   first, as today. `None` does not count either.
7. **Search** is disabled while the list loads for the first time, so that a quick click does not pay for a
   search without the default schema. If loading fails, searching is possible, without a schema.
8. While no schema is selected and the list is not loading, a note next to **Search** says
   `No output schema: this search gives results only, no PDF.` It is a hint, not an error.

## Cost

The price per search does not change as far as we know: $0.007 for `auto` and $0.012 for `deep`. Exa lists no extra
charge for `outputSchema`, but does not state outright that it is free (see 006). Writing the text takes Exa a few
seconds more; `None` stays the faster choice.

## Files

```
search/app/output_schemas.py             # + text_briefing
search/tests/                            # new and updated
webapp/src/types/search.ts               # name of the default schema
webapp/src/stores/search.ts              # selects it; badge; no search during the first load
webapp/src/views/CreateQueryView.vue     # the note
```

No new dependency, endpoint or setting.

## Acceptance criteria

- `uv run pytest` passes in `search/`, with no call to Exa. Tests cover:
  - `GET /schemas` lists `text_briefing`, with `id` null and no extractor;
  - a search with `schema_name: "text_briefing"` (fake Exa client) sends the schema to Exa and to `report`, and returns
    the text in `output.content`, with `extracted` null;
  - a search without a schema is still sent without one.
- `npm run build` passes in `webapp/`.
- **Manual, by the owner**, with `search` and `report` running. The first two use Exa credits, one search each:
  - open the page, type a query and click **Search**, nothing else: the PDF can be downloaded, and has the briefing
    as its summary, with sources;
  - the same in `deep` mode;
  - pick `None`: the note appears; go to History and back: `None` is still selected; reload: `text_briefing` is selected;
  - delete a saved schema: `text_briefing` is selected;
  - stop `search` and reload: the note appears, and **Optional parameters** shows why the list could not be loaded.

## Open questions

- None.
