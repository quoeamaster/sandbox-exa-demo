# 011b · search · Save schemas in SQLite

- **Services:** `search` (API and checks) and `report` (storage), both Python 3.13, FastAPI
- **Status:** Approved (2026-12-29), with four clarifications approved the same day (rules 5, 6, 10, 11 and Known limitations)
- **Parent:** `011-search-create-custom-output-schemas`
- **Type:** sub-PRD (one PR, about 4 source files in `search`, 4 in `report`, plus tests and READMEs)

## Goal

User-created output schemas are saved, can be updated and soft-deleted, survive a restart, and can be used in
`POST /search` like the built-in one.

```
webapp -> GET    /schemas     (search: built-in + saved)   -> report -> reports.db
webapp -> POST   /schemas     (search: checks the schema)  -> report -> reports.db
webapp -> PUT    /schemas/12  (search: checks the schema)  -> report -> reports.db
webapp -> DELETE /schemas/12  (search: passes it on)       -> report -> reports.db (sets deleted_at)
```

## Scope

**In**
- A table `output_schemas` in the existing `reports.db`, and internal endpoints of `report` for it.
- `POST /schemas`, `PUT /schemas/{id}` and `DELETE /schemas/{id}` in `search`; `GET /schemas` and `POST /search` also use the saved schemas.

**Out**
- Restoring a deleted schema, keeping earlier versions, and storing a system prompt (see parent).
- Moving `article_key_facts` into the database.

## Requirements

### Storage (`report`)

1. Table `output_schemas` in `reports.db`, created at start if missing. Existing reports are not touched.

   | column | type | note |
   |---|---|---|
   | `id` | INTEGER PRIMARY KEY AUTOINCREMENT | the running number; identifies the schema |
   | `name` | TEXT NOT NULL | not unique |
   | `description` | TEXT NOT NULL | |
   | `recommended_mode` | TEXT NOT NULL | `auto` or `deep` |
   | `schema_json` | TEXT NOT NULL | field order kept: it sets the section order of the report |
   | `created_at` | TEXT NOT NULL | UTC, ISO 8601 |
   | `updated_at` | TEXT | UTC; null until the first edit |
   | `deleted_at` | TEXT | UTC; null unless deleted |

2. Internal endpoints: `POST /schemas`, `GET /schemas` (newest first), and `GET`, `PUT`, `DELETE /schemas/{id}`.
   `report` stores what `search` has checked and does not repeat the checks.
   - `PUT` replaces name, description, mode and schema, and sets `updated_at`. The `id` stays.
   - `DELETE` only sets `deleted_at`. No row is ever removed, and its number is never used again.
   - A deleted schema is treated like an unknown one everywhere: not listed, and `404` for the other endpoints.
3. Only `report` opens the database. No new folder, mount, setting or dependency.

### Save, update, delete (`search`)

4. Body of `POST /schemas` and `PUT /schemas/{id}`:

   ```json
   { "name": "company_funding", "description": "Funding per company", "recommended_mode": "deep",
     "schema": { "type": "object", "properties": { "verdict": { "type": "string" } } } }
   ```

   | field | rule |
   |---|---|
   | `name` | 1 to 64 characters, not blank; may repeat an existing name |
   | `description` | 1 to 200 characters, not blank |
   | `recommended_mode` | `auto` (default) or `deep` |
   | `schema` | a JSON object, at most 20,000 characters as JSON, valid under rule 5 |

5. **Structure check before saving or updating.** The schema must pass the existing check (object or text, at most 10
   top-level fields, at most one nested object level, lists declare `items`) and these extra ones, which catch
   typing mistakes before they cost an Exa search:
   - every field has one known type: `string`, `number`, `integer`, `boolean`, `array` or `object`;
   - every object has at least one property;
   - a list does not directly contain another list;
   - names in `required` exist in `properties`.

   The extra checks apply to saving only. An inline `output_schema` in `POST /search` is checked as today, with one fix
   for both: a nested object whose `properties` is not an object gives `422`. Until now it caused a `500`.
6. Answers:

   | status | when |
   |---|---|
   | `201` | `POST`: saved; the body is the schema's entry as in `GET /schemas`, with its `id` |
   | `200` | `PUT`: updated; same body |
   | `204` | `DELETE`: deleted |
   | `404` | `PUT`, `DELETE`: the `id` is unknown, already deleted, or outside SQLite's integer range |
   | `422` | invalid JSON or a broken rule; the message names the field, e.g. `articles[].price` |
   | `502` | `report` is down, too slow or failing; the change is not confirmed |
   | `503` | `EXA_API_KEY` is not set, as for `GET /schemas` |

   Built-in schemas have no `id`, so they cannot be updated or deleted.

### Using saved schemas (`search`)

7. `GET /schemas` lists the built-in schemas first, then the saved ones, newest first. Each entry gets a new field
   `id`: the running number, or `null` for a built-in schema. `has_extractor` is `false` for saved ones.
8. If `report` cannot be reached, `GET /schemas` answers `502` with the reason. The webapp already shows this with a
   **Retry** button, and searching without a schema still works. Leaving the saved schemas out silently would look
   as if they were lost.
9. `POST /search` gets a new optional field `schema_id` for a saved schema. `schema_name` stays for built-in ones.
   At most one of `schema_id`, `schema_name` and `output_schema` may be sent; `system_prompt` is allowed with each.
10. The saved schema is fetched **before** Exa is called, so a problem costs no credits: `422` for an unknown
    or deleted `schema_id` or one outside SQLite's integer range, `502` if `report` cannot be reached.
11. Exa gets the full schema. `report` gets the full schema, the `schema_id` and the schema's name, so the record and
    the PDF show which one was used. `extracted` is `null`: an
    extractor runs only for a built-in schema, never because a saved schema has the same name. Later edits or a delete do not change past reports.

## Files

```
report/app/database.py          # table, insert, list, get, update, soft delete
report/app/main.py              # the five internal endpoints
report/app/models.py            # + schema_id in the request
report/app/compose.py           # shows the schema's number in the PDF's search request
search/app/output_schemas.py    # extra checks for saving
search/app/models.py            # body of POST and PUT, schema_id, id in the list
search/app/main.py              # POST, PUT, DELETE; the schema is fetched before the search
search/app/report_client.py     # the calls to report
report/tests/, search/tests/    # new and updated
search/README.md, docker/README.md
```

No new dependency.

## Acceptance criteria

- `uv run pytest` passes in `report/` and `search/`, with no call to Exa. Tests cover:
  - `report`: save, list, get, unknown id; two schemas with the same name get different ids; field order is kept;
    a database from before this change gets the table and keeps its reports;
  - update: same `id`, new content, `updated_at` set; a past report's stored schema is unchanged;
  - delete: gone from the list, `404` for a second delete or an update, but the row is still in the table with `deleted_at`;
  - `search`: save, list, then search by `schema_id` (fake Exa client and fake `report`); Exa and `report` get the full schema;
  - `422` for each rule in 4, 5 and 9, for invalid JSON, and for an unknown or deleted `schema_id`; `503` without a key;
  - `502` for `report` down, too slow or failing, and that Exa is not called in that case;
  - `article_key_facts` works as before, including its extractor.
- **Manual, by the owner:**
  - save a schema with `curl`, restart both services, and see it in `GET /schemas`;
  - update it, delete it, and find the row with `sqlite3` (I add the command to `docker/README.md`);
  - the History page still shows the earlier searches.

## Known limitations

- If the same schema is edited in two browser tabs, the last save wins.
- Until `011c`, the webapp lists saved schemas but sends their name as `schema_name`. Searching with one there gives
  `422`, or uses the built-in schema if the names match. Until then, use saved schemas with `curl` only.

## Open questions

- None.
