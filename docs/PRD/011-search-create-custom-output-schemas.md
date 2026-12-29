# 011 · search · Create custom output schemas (parent)

- **Services:** `report`, `search`, `webapp`
- **Status:** Draft, waiting for approval
- **Type:** parent PRD, no code of its own; one PR per sub-PRD
- **Depends on:** `005b` (transformation engines), `007` (report after each search), both merged

## Goal

The user creates an output schema in the browser, from scratch or as a copy of an existing one, and can edit or
delete it later. It is saved, can be picked for any later search, and that search gets a readable PDF report, whatever fields the schema has.

Today the only schema, `article_key_facts`, is hard-coded in `search`, and `report` can only render that shape.

## Sub-PRDs, in order

| # | delivers | depends on |
|---|---|---|
| `011a-report-render-any-output-schema` | a generic engine: any valid schema gives a PDF | none |
| `011b-search-save-schemas-in-sqlite` | table `output_schemas` in `reports.db`, endpoints to save, update and soft-delete, saved schemas usable in `POST /search` | none (coded after a) |
| `011c-webapp-manage-output-schemas` | the buttons **New**, **Copy**, **Edit**, **Delete**, and the popup | b |

`report` goes first, so that every schema created later gets a report from its first search. Each PR works on its
own: 011a can be tried with an inline `output_schema`, 011b with `curl`.

## Main design choices

### 1. The report is built from the schema, not from the system prompt

| option | verdict |
|---|---|
| **By schema shape** (chosen) | The schema says which fields exist and whether each is a text, a list or a table. Fixed rules turn that into sections. No LLM, no extra cost, and the same response always gives the same report |
| By system prompt | It is free text, optional, and written for Exa. It says how to fill the fields, not how to lay them out. It still shapes the report, because it shapes the content Exa returns |
| By an LLM that writes the HTML | Handles anything, but adds a key, a cost per report, waiting time, varying layouts, and the risk of changed facts |

The lookup: if a specific engine matches the schema's shape, it is used; if none matches, the generic engine is.
`article_key_facts` therefore keeps its own layout.

### 2. Copying a schema must not lose fields in the report

The `article_key_facts` engine accepts any schema that *contains* its fields, and ignores the others. A user who
copies `article_key_facts` and adds `sentiment` would pay for that field and never see it in the main part of the
report. 011a therefore limits that engine to its exact fields; a copy with other fields uses the generic engine.

### 3. One database: a table in `reports.db`, opened only by `report`

The new table `output_schemas` goes into the existing `reports.db`. `search` reads and writes it through `report`'s
internal API, as the History page already does.

- **Why not a second database:** it would need its own folder, mount, setting and permissions, for one small table.
- **Locking:** two tables in one SQLite file are no problem at this volume: writes take milliseconds, and a second
  writer waits its turn. The real risk is two *containers* opening the same file, because file locks are not
  dependable on Docker Desktop's shared folders. With `report` as the only one that opens it, this cannot happen.
- **Price:** saved schemas need `report` to be running. Without it there would be no PDF either.

### 4. Saved schemas are identified by a running number

Names may repeat, so there is no name conflict to check. The list shows the number with the name, e.g.
`#12 · company_funding`, and a search refers to a saved schema by its `id`.

### 5. Built-in schemas stay in the code

`article_key_facts` has an extractor, which is Python code and cannot be stored in a table. `GET /schemas` lists
built-in and saved schemas together, so the user sees one list. A built-in schema can be copied, but not edited
or deleted.

### 6. Edit changes the row, delete only hides it

- **Edit** updates the schema under the same number. Past reports do not change: each record in `reports` keeps the
  full schema that was used for its search.
- **Delete** is a soft delete: the row stays in SQLite with a `deleted_at` date, and is no longer listed or usable.

## Scope

**Out, for all sub-PRDs**
- Restoring a deleted schema in the webapp, earlier versions of an edited schema, and editing or deleting built-in ones.
- A visual field-by-field schema builder: the popup has a plain textarea for JSON with a starter example.
- Storing a system prompt with a schema.
- Extractors for user-created schemas (`extracted` is `null` for them).
- User accounts: every saved schema is visible to everyone who can open the webapp.
- Charts, and creating missing reports of past searches again.

## Acceptance criteria

- All sub-PRs are merged; `uv run pytest` passes in `report/` and `search/`, with no call to Exa.
- **Manual, by the owner:** in the browser, copy `article_key_facts`, add a field, save it, search with it, and
  find the new field in the downloaded PDF. Then the same with a schema written from scratch, edit it, and delete it.

## Decisions

Owner's answers, 2026-12-29:

- A basic textarea for JSON is enough. The JSON is checked before it is saved: syntax and structure.
- Schemas are stored in `reports.db`, not in a second database.
- Names may repeat. The database gives each saved schema a running number (`id`), which identifies it.
- Saved schemas can be edited, and deleted with a soft delete. The list in the webapp is refreshed after every change.
- A specific engine is used if it matches the schema's shape, otherwise the generic one.

## Open questions

- None.
