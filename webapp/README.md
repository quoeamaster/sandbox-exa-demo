# webapp

Vue 3 + Vite + TypeScript SPA (vue-router, Pinia, Tailwind CSS v4, lucide icons).
In production the [`search`](../search/README.md) service serves the built `dist/`, and the `webapp` image is only
a build stage for it. See `docs/PRD/003-*` and the root `AGENTS.md`.

## Views

| route | view | what | API calls (to `search`) |
|---|---|---|---|
| `/` | `HomeView.vue` | landing page | none |
| `/create` | `CreateQueryView.vue` | write a query, pick mode and output schema, manage saved schemas, see results, download the report | `GET/POST/PUT/DELETE /schemas`, `POST /search`, `GET /reports/{id}/pdf` |
| `/history` | `HistoryView.vue` | the latest 100 searches, filter, see a stored request / response | `GET /reports`, `GET /reports/{id}`, `GET /reports/{id}/pdf` |
| anything else | | redirects to `/` | |

## How it talks to the backend

```
  browser
  +-----------------------------------------------+
  |  views/  ->  stores/search.ts (Pinia)         |
  |      |              |                         |
  |      v              v                         |
  |  api/search.ts, api/reports.ts                |
  |      |                                        |
  |      v                                        |
  |  api/client.ts  (fetch, errors -> ApiResult)  |
  +-----------------------------------------------+
         |  same origin: /search /schemas /reports /health
         v
  dev:   Vite :5173  --proxy-->  search :8000
  prod:  search :8000 (serves this SPA and the API)
```

| folder | what |
|---|---|
| `src/views/` | one component per route |
| `src/components/` | menu bar, dialogs (modal, schema editor, stored record), JSON viewer, download button |
| `src/stores/search.ts` | Pinia store: the search form, its results, the schema list |
| `src/api/` | typed calls to the search API |
| `src/types/` | request / response types, limits, `DEFAULT_SCHEMA_NAME` |
| `src/router/index.ts` | routes and the menu bar entries |
| `src/style.css` | Tailwind and the reusable classes below |

## Run and build

| step | command |
|---|---|
| install deps from lock | `npm ci` |
| dev server (:5173, proxies `/search`, `/schemas`, `/reports`, `/health` to `SEARCH_PROXY_TARGET`) | `npm run dev -- --host 0.0.0.0` |
| type-check + build to `dist/` | `npm run build` |
| preview the build | `npm run preview -- --host 0.0.0.0` |

Settings: see `.env.example`. Defaults need no `.env` (same-origin API, proxy to `http://localhost:8000`).
The dev server needs `search` (and `report`) running.

## Conventions

Add a view: create `src/views/XxxView.vue` and add one route in `src/router/index.ts`
(with `meta.menu` to show it in the top menu bar). `/search`, `/schemas`, `/reports` and `/health` are API
paths: do not use them for a view.

Reusable classes (`@layer components` in `src/style.css`); utilities on the same element win over them:

| class | use |
|---|---|
| `form-field` | text input, textarea, select |
| `form-label` | label above a field |
| `btn` + `btn-primary` or `btn-secondary` | button with an icon and a label |
| `btn-icon` | small button with only an icon |
