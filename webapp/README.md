# webapp

Vue 3 + Vite + TypeScript SPA (vue-router, Pinia, Tailwind CSS v4, lucide icons).
In production the `search` service serves the built `dist/`; see `docs/PRD/003-*` and the root `AGENTS.md`.

| step | command |
|---|---|
| install deps from lock | `npm ci` |
| dev server (:5173, proxies `/search`, `/schemas`, `/reports`, `/health` to `SEARCH_PROXY_TARGET`) | `npm run dev -- --host 0.0.0.0` |
| type-check + build to `dist/` | `npm run build` |
| preview the build | `npm run preview -- --host 0.0.0.0` |

Settings: see `.env.example`. Defaults need no `.env` (same-origin API, proxy to `http://localhost:8000`).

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
