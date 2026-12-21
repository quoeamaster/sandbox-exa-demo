# 001 · search · Create Exa search request

- **Service:** `search` (Python, FastAPI, `exa-py`)
- **Status:** Approved, implemented (awaiting PR)
- **Type:** single PRD (one PR, 6 source files + 3 test files)

## Goal

`POST /search` builds a validated Exa search request and returns the results. It supports only
the `auto` and `deep` modes, rejects bad parameters before anything reaches Exa, and accepts an
optional `output_schema`. The schema is either a plain-text description or a structured JSON object,
or the name of a schema kept in a small in-code repository.

## Scope

**In**
- Request model with mode-aware validation (`auto`, `deep` only).
- Optional `output_schema` (text or object) or `schema_name` (from the repository).
- Output-schema repository: a schema definition type, a registry, and an optional extractor per schema.
  One sample schema to prove the pattern.
- Response that also carries Exa's synthesized `output` (content + grounding) when a schema was sent.
- Unit tests (pytest) for validation, the repository, and the endpoint with Exa mocked.

**Out** (later PRDs if needed)
- Other Exa modes (`lite`, `fast`, `deep-lite`, `instant`, …), streaming, `/contents`, `/answer`, `/agent`.
- Filters: domains, dates, `num_results`, `user_location`, freshness, `text`/`summary` contents.
- A `GET /schemas` listing endpoint for the webapp (add with the webapp search-form PRD).
- Calling the `report` service.
- More than one sample schema; real extractors are built with the report feature.

## Request (`POST /search`, JSON)

| field | type | rule |
|---|---|---|
| `query` | string, 1–2000 chars | required |
| `mode` | `"auto"` \| `"deep"` | default `"auto"`; any other value → 422. **`mode` is Exa's `type`** (renamed in our API; sent to Exa as `type=mode`) |
| `objective` | string ≤ 4096 | optional, both modes |
| `system_prompt` | string ≤ 4096 | optional; **only allowed with `output_schema` or `schema_name`** (it only guides synthesis) |
| `output_schema` | string \| object | optional, see below |
| `schema_name` | string | optional; must exist in the repository; **mutually exclusive with `output_schema`** |
| `additional_queries` | string[] (1–5 items) | **`deep` only**; sent with `auto` → 422 |

Unknown fields → 422 (`extra="forbid"`), so a client cannot slip unsupported Exa options through.

### `output_schema` forms

- **String** → sent as `{"type": "text", "description": "<string>"}` (plain-text output). Empty string → 422.
- **Object** → a JSON schema sent as is, after these checks:
  - top level `"type": "object"` (or `"type": "text"` with a `description`);
  - `properties` present and not empty;
  - at most one level of nested object, and arrays declare `items` (the build-with-exa guidance:
    "a handful of named fields, one nested object at most");
  - max 10 top-level properties. Exa's guidance: `/search` synthesizes the output from one search
    (a few with `deep`), so wide schemas come back half-filled; jobs that need many columns belong on
    Exa's Agent API (async, multi-step, polled). We do **not** route to the Agent API: the 422 message
    asks the client to trim the schema.
- Invalid schema → 422 with a message naming the rule that failed.

### Errors

- Validation errors: **422**, FastAPI's standard `detail` list, each with a readable message. Exa is never called.
- `EXA_API_KEY` missing: **503** (as today).
- Exa call fails: **502** with Exa's message (as today).

## Exa call

Always: `query`, `type=mode`, `contents={"highlights": True}` (the build-with-exa recommended request).
Added only when given: `objective`, `system_prompt`, `output_schema`, `additional_queries` (SDK snake_case kwargs).
Nothing else is ever sent.

## Response

Existing `SearchResponse` / `SearchResult` stay. The new fields go on **`SearchResponse` only**
(`SearchResult` is unchanged): Exa returns `output` once per request, synthesized across all results,
not per result, and `mode` / `extracted` are per request too.

| field | type | when |
|---|---|---|
| `mode` | string | always (echo of the mode used) |
| `output` | `{content: str \| object, grounding: list}` \| null | when a schema was sent and Exa returned output |
| `extracted` | object \| null | when `schema_name` was used and that schema has an extractor |

## Output-schema repository

- `OutputSchemaDef`: `name`, `description`, `schema` (dict or text), `recommended_mode`,
  `extractor: Callable[[output.content], dict] | None`.
- Registry: `register(def)`, `get(name)` (unknown name → validation error), `names()`.
- One sample: `article_key_facts` (per article: `url`, `headline_fact`, `key_figures[]`),
  with a small extractor that flattens it into a list of rows. Real schemas and extractors for
  reports come with the report PRDs.

## Files (9)

1. `search/app/main.py`: endpoint uses the new modules; the old inline models / Exa call are removed
   (or commented out where kept for reference).
2. `search/app/models.py`: request / response models and validators.
3. `search/app/exa_search.py`: request → SDK kwargs, Exa call, response mapping.
4. `search/app/output_schemas.py`: `OutputSchemaDef`, registry, sample schema + extractor.
5. `search/tests/test_models.py`: every validation rule (accept and reject).
6. `search/tests/test_output_schemas.py`: registry and sample extractor.
7. `search/tests/test_search_api.py`: endpoint via `TestClient` with Exa **mocked** (no network), using
   realistic fake Exa responses (results with highlights; `output` with content + grounding for schema
   requests). Real Exa calls are never made in tests.
8. `search/pyproject.toml`: dev deps `pytest`, `httpx`.
9. `search/uv.lock`

## Acceptance criteria

- `mode` other than `auto`/`deep`, `additional_queries` with `auto`, `system_prompt` without a schema,
  both `output_schema` and `schema_name`, unknown `schema_name`, an invalid schema or an unknown field
  each return 422 **and the Exa client is never called** (asserted in tests).
- A valid request calls Exa with exactly the fields listed under "Exa call".
- String `output_schema` reaches Exa as `{"type": "text", "description": ...}`.
- `uv run pytest` passes with no network access.

## Decisions (resolved questions)

1. Endpoint tests run with Exa mocked using realistic fake responses; no test calls the real Exa API.
2. Guard limits kept: ≤ 10 top-level schema properties, 1–5 `additional_queries`.
3. Our API field stays `mode`, documented as Exa's `type`.
