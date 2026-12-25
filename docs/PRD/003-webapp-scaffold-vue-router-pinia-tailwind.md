# 003 · webapp · Scaffold Vue app with router, Pinia and Tailwind

- **Service:** `webapp` (Vue 3 + Vite + TypeScript, Node 24, npm)
- **Status:** Approved
- **Type:** single PRD (one PR, ~25 files incl. config / generated)
- **Depends on:** `002-search-spa-fallback-and-schema-list` (clean-URL reloads in production, `GET /schemas`)

## Goal

Stand up the SPA quickly, structured so a new view / pane is one new file plus one route entry.
It ships a top menu bar and two routes: a simple landing page, and a "create query" page that sends a
search, with its optional parameters, to `POST /search` and shows the raw response for manual verification.

## Scope

**In**
- Vite + Vue 3 + **TypeScript** scaffold (`--template vue-ts`), with the generated demo content removed.
- `vue-router` (HTML5 history, **clean URLs**), `pinia` (state), Tailwind CSS v4 (`@tailwindcss/vite`),
  `lucide-vue-next` (icons).
- App shell: a top **menu bar** with the app name and icon + label entries (`Home`, `Create query`),
  showing which entry is active, plus `<RouterView />`.
- Route `/`: landing page, a title and a couple of sentences. Navigation is through the menu bar.
- Route `/create`: query form with a collapsible "Optional parameters" section; calls `POST /search`;
  shows the response in a read-only viewer.
- Pinia store for the search; typed API client; TypeScript types mirroring the `search` models.
- API base URL that works in dev and production with no code change (see "API URL").
- `webapp/.gitignore` (Vite template, checked against the root `.gitignore`); `webapp/.env.example`.

**Out** (later PRDs)
- Inline custom `output_schema` (text / JSON editor): only `schema_name` from the repository for now.
- Formatted rendering of results / `output` / `extracted`; report (PDF) generation.
- Unit tests (manual testing this phase), lint / format setup.
- Landing page content and design (revisited later), dark mode, i18n.

## Requirements

### Structure (how to add a view later)

```
webapp/src/
  main.ts                createApp + router + pinia, imports style.css
  App.vue                <AppMenuBar /> + <RouterView />
  style.css              @import "tailwindcss";
  config.ts              API base URL from import.meta.env
  router/index.ts        route table (lazy-loaded views); the menu bar is built from it
  stores/search.ts       Pinia store (setup style)
  api/client.ts          fetch wrapper: JSON, error normalisation
  api/search.ts          postSearch(), getSchemas()
  types/search.ts        SearchRequest, SearchResponse, SchemaInfo, …
  components/AppMenuBar.vue
  components/JsonViewer.vue   read-only viewer + copy button
  views/HomeView.vue
  views/CreateQueryView.vue
```

Adding a pane = `views/XxxView.vue` + one route entry. The menu bar shows routes that have
`meta: { menu: { label, icon } }`, so a route with that meta appears in the menu without editing the bar.
Views are lazy-loaded (one chunk each). Unknown routes redirect to `/`.

### API URL (dev and production)

- Code calls `${API_BASE_URL}/search` and `${API_BASE_URL}/schemas`. `API_BASE_URL` comes from
  `VITE_API_BASE_URL`, read at build time, **default `""` = same origin**.
- **Production:** `search` serves the built SPA, so same origin works with the default; no setting needed.
  Clean-URL reloads work through the fallback from PRD 002.
- **Dev:** `vite.config.ts` proxies `/search`, `/schemas` and `/health` to `SEARCH_PROXY_TARGET`
  (default `http://localhost:8000`, the `search` service in the sandbox). Vite itself serves `index.html`
  for clean URLs.
- `VITE_API_BASE_URL` is only needed if the SPA is ever hosted apart from `search` (e.g. the standalone
  nginx image on :8080). That case would also need CORS on `search`, which is out of scope here; this is
  documented in `.env.example`.

### Create query page (`/create`)

Main fields:
- `query` textarea (required, 1–2000 chars, live counter).
- `mode`: `auto` (default) / `deep`, segmented toggle with one line of help each.

**Optional parameters** (collapsible, closed by default; a badge shows how many are set):
- `schema_name`: dropdown loaded from `GET /schemas` ("None" + each schema's name and description).
  Picking one shows its JSON schema (read-only) and its recommended mode.
  `GET /schemas` returns `[{ name, description, recommended_mode, schema, has_extractor }]`; if it fails
  (e.g. **503** `EXA_API_KEY is not set`), the error is shown next to the dropdown, which keeps only "None".
- `system_prompt`: textarea ≤ 4096, **enabled only when a schema is picked** (backend rule).
- `objective`: textarea ≤ 4096.
- `additional_queries`: 1–5 text inputs (add / remove), **shown only when mode = `deep`** (backend rule).
- Empty optional fields are left out of the request body.

Submit: a button with a spinner while loading (disabled meanwhile and while the form is invalid).

**Output** (for manual verification):
- A summary line: HTTP status, elapsed time, number of results, `request_id`.
- **Response:** read-only, monospace, scrollable viewer of the pretty-printed JSON response
  (all of `results`, `output` and `extracted`), with a **Copy** button.
- **Request sent:** a collapsible read-only viewer of the JSON body actually sent.
- Errors appear in the same viewer: the status, and the API's `detail` (the 422 list as is) or "search service
  unreachable" on a network failure. The form stays usable.
- The store keeps the last form values, request and response, so leaving and returning keeps them.

### Styling

Tailwind utilities only, no component library; neutral, responsive, single column under the menu bar.

## Files (~25)

Source (hand-written): `src/main.ts`, `App.vue`, `style.css`, `config.ts`, `router/index.ts`,
`stores/search.ts`, `api/client.ts`, `api/search.ts`, `types/search.ts`, `components/AppMenuBar.vue`,
`components/JsonViewer.vue`, `views/HomeView.vue`, `views/CreateQueryView.vue`, `src/vite-env.d.ts` (env typing).

Config / generated: `package.json`, `package-lock.json`, `vite.config.ts`, `tsconfig.json`,
`tsconfig.app.json`, `tsconfig.node.json`, `index.html`, `.gitignore`, `.env.example`, `README.md`
(trimmed to the commands), `public/` favicon.

Scaffold note: `webapp/` already holds `node_modules/` (a Docker volume), so the template is generated in a
scratch folder and copied in.

## Scope change: search test isolation (added during code review)

Building the webapp creates `webapp/dist`, which the sandbox serves via `STATIC_DIR`. Since `search/app/main.py`
mounts the SPA at import time, that real build shadowed the fake SPA in
`search/tests/test_spa.py::test_api_routes_are_not_shadowed` and the test failed (a test from PRD 002 that
depended on the environment). Fix, tests only: `search/tests/conftest.py` sets `STATIC_DIR` to a folder that
does not exist before importing the app. No change to `search` source code.

## Acceptance criteria (manual testing)

- `npm ci && npm run build` (`vue-tsc -b && vite build`) succeeds with no type errors; `dist/` is git-ignored.
- Dev (`npm run dev -- --host 0.0.0.0`, `search` on :8000): menu bar navigates between `/` and `/create`;
  reloading `/create` works; the schema dropdown is filled from `GET /schemas`.
- A query in `auto` mode returns and shows the pretty JSON response; Copy works.
- `deep` mode shows the additional-queries inputs; `system_prompt` is only editable with a schema picked;
  a run with `article_key_facts` shows `output` and `extracted` in the response.
- A 422 / 503 / network error is shown readably.
- Production (`docker compose --profile prod up -d --build search report`, port 8000): the same flows work
  at `http://localhost:8000`, including a reload on `/create`.
- `git status` shows no `node_modules/` or `dist/`.
- `cd search && uv run pytest` passes whether `webapp/dist` exists or not.
