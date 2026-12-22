# 002 · search · SPA fallback and output-schema list

- **Service:** `search` (Python, FastAPI)
- **Status:** Approved
- **Type:** single PRD (one PR, 2–3 source files + 2 test files)
- **Needed by:** `003-webapp-scaffold-vue-router-pinia-tailwind` (clean URLs + schema dropdown)

## Goal

Two small backend changes the webapp needs in production:
1. **SPA fallback:** the SPA uses clean URLs (`/create`), so `search` must answer such a path with
   `index.html` instead of 404. Today `StaticFiles(html=True)` returns 404 when you reload `/create`.
2. **`GET /schemas`:** lists the output-schema repository, so the webapp can offer `schema_name` as a
   dropdown. PRD 001 deferred this endpoint to the webapp search-form PRD.

## Scope

**In**
- An SPA static-files mount: an existing file is served as-is. Any other `GET` path that is not an
  API route and **has no file extension** returns `index.html` (200).
- Unknown paths **with** an extension (e.g. `/missing.js`) stay 404, so a broken asset fails loudly
  rather than returning HTML.
- API routes (`/search`, `/health`, `/schemas`) always take precedence.
- `GET /schemas` → `200`, a list sorted by name:
  `[{ "name", "description", "recommended_mode", "schema", "has_extractor" }]`.
  The schema JSON is included so the UI can show the user what they are choosing.
- Unit tests for both.

**Out**
- CORS (not needed: in production `search` serves the SPA from the same origin, and in dev the Vite proxy
  forwards the calls). Add it in a later PRD only if the webapp gets hosted on another origin.
- Changes to `/search`. No new schemas.

## Requirements

- Mounting moves into a small function, `mount_spa(app, static_dir)`, so tests can mount a temporary
  directory. `main.py` still calls it with `STATIC_DIR`, and it is still skipped when the directory is missing.
- `GET /schemas` response model `SchemaInfo` lives in `models.py`. The handler reads
  `output_schemas.names()` / `get()`. It never calls Exa, but it **fails fast with 503 when `EXA_API_KEY`
  is unset**, the same as `/search`, so the UI never shows a schema list for a service that cannot search.
  The key check is a FastAPI dependency (`require_exa_key`), and only unit tests override it.

## Files

1. `search/app/main.py`: `GET /schemas`, call `mount_spa`.
2. `search/app/spa.py`: `SPAStaticFiles` (fallback rule) + `mount_spa`.
3. `search/app/models.py`: `SchemaInfo`.
4. `search/tests/test_spa.py`: file served; `/create` and `/a/b` → index.html; `/missing.js` → 404;
   `/health` and `POST /search` are not shadowed. Uses `tmp_path`.
5. `search/tests/test_schemas_api.py`: lists `article_key_facts` with its schema (key check overridden);
   503 when `EXA_API_KEY` is unset; no Exa call.

## Acceptance criteria

- `uv run pytest` passes with no network access.
- With `STATIC_DIR` pointing at a built SPA: `GET /create` returns `index.html`; `GET /health` still returns JSON.
- `GET /schemas` returns `article_key_facts` in unit tests, where the key check is overridden.
- With `EXA_API_KEY` unset (no override), `GET /schemas` returns **503** `EXA_API_KEY is not set` (tested).
