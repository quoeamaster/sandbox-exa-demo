# 013 · search · Run standalone from built images

- **Services:** `search` (image with the SPA inside) and `report` (image only, no code change); deploy config and docs
- **Status:** Approved (2026-12-30)
- **Type:** single PRD (one small PR: no Python source change; about 6 config / doc files)
- **Depends on:** `012` (merged), and the docs PR (READMEs) being merged first

## Goal

Run the app from the two built images, `exa-demo-search` and `exa-demo-report`, in a new folder that holds
only a compose file, a `.env` and a `repo-reports/` folder. No source code, and no clone of this repo.

```
<deploy folder>/                  e.g. ~/exa-demo  (anywhere, not inside the repo)
├── compose.yaml                  copied from deploy/compose.yaml: images only, no build
├── .env                          EXA_API_KEY (copied from deploy/.env.example)
└── repo-reports/                 chmod a+rwx, once
    ├── reports.db                created by report at start: tables reports + output_schemas
    └── 000001/report.pdf         one folder per report, 6-digit id
```

## What is missing today (findings)

1. **No image-only compose file.** The root `compose.yaml` builds from source (`build:` with the repo as context,
   `docker/*.dockerfile`). It also holds the sandbox, the `prod` profile and the webapp build service.
   `target-prod/compose.yaml` is an exact copy of it. It can only start images that are already cached locally:
   any `--build`, or a missing image, fails because the source is not there.
2. **The SPA in `exa-demo-search` can be out of date.** `search.dockerfile` copies the SPA out of a separate
   `exa-demo-webapp` image (`additional_contexts: webapp: "service:webapp"`). Compose rebuilds it with
   `--build search`, but a plain `docker build` (as in the Dockerfile comment) takes whatever
   `exa-demo-webapp:latest` exists. So the search image may hold an old webapp.
3. **No deploy instructions** for a folder outside the repo: which files, the `repo-reports` permissions,
   and how to start, stop, update and check the app.
4. **Images are only `:latest`**, so there is no simple way to tell which build is running or to go back to the previous one.
5. **Clashes with the sandbox and the repo's prod profile:** they use the same port (`127.0.0.1:8000`) and the
   same container names (`exa-demo-search`, `exa-demo-report`). Only one of them can run at a time.

Already fine, nothing to change:
- Only `report` opens `repo-reports/` (PDFs and `reports.db`, PRD 011b). `search` needs no volume.
- `report` creates `reports.db` and its tables at start, and stops with a clear message if `/reports` is not writable.
- Fonts and templates are inside the report image (`report/app/assets`). The webapp calls the API with relative URLs.
- Both images have a `HEALTHCHECK`. `search` waits for a healthy `report`.

## Scope

**In**
- `search.dockerfile` builds the SPA itself, in a Node build stage from `webapp/`. The `exa-demo-search` image is then
  always built from the same source as the webapp, and does not depend on the `exa-demo-webapp` image.
- Root `compose.yaml`: the `search` build drops `additional_contexts`. `webapp` stays as an optional image (see Open questions).
- New `deploy/` folder in the repo, to copy into the new folder:
  - `deploy/compose.yaml`: services `search` and `report` with `image:` only (no `build:`), no profile, no sandbox.
  - `deploy/.env.example`: `EXA_API_KEY`, and optional `IMAGE_TAG` and `REPORTS_HOST_DIR`.
  - `deploy/README.md`: steps for the new folder (below).
- Image tag: the repo `compose.yaml` and `deploy/compose.yaml` use `${IMAGE_TAG:-latest}`, so a release can be built as
  `IMAGE_TAG=v0.1.0` and run by the same tag.
- Docs: a short "standalone deploy" section in the root `README.md` and `docker/README.md`, linking `deploy/README.md`.

**Out**
- Pushing to an image registry (GHCR, Docker Hub), and CI that builds the images.
- Running on another host. The documented way is `docker save` / `docker load`, one command each, without new tooling.
- HTTPS, a reverse proxy, access from the LAN (the port stays bound to `127.0.0.1`), and auth.
- Backups of `repo-reports/`, and moving reports to other storage (e.g. Google Drive).
- Removing `docker/webapp.dockerfile`.
- Any change to the Python or Vue code.

## Requirements

### Image build (in the repo)

1. `docker/search.dockerfile` gets a stage `FROM node:24-bookworm-slim AS webapp` that runs `npm ci` and
   `npm run build` in `webapp/`, then copies `dist/` to `/app/static`. The rest of the file stays as is.
2. The build needs only the repo root as context: `docker build -f docker/search.dockerfile -t exa-demo-search .` works
   without any other image or `--build-context`.
3. One build command in the repo makes both images:
   `docker compose --profile prod build search report` (optionally with `IMAGE_TAG=v0.1.0`).

### `deploy/compose.yaml`

4. Services:

   | service | image | ports | volumes | env |
   |---|---|---|---|---|
   | `report` | `exa-demo-report:${IMAGE_TAG:-latest}` | none (internal) | `${REPORTS_HOST_DIR:-./repo-reports}:/reports` | `REPORTS_DIR=/reports` |
   | `search` | `exa-demo-search:${IMAGE_TAG:-latest}` | `127.0.0.1:8000:8000` | none | `.env` (required), `REPORT_URL=http://report:8001` |

5. `search` uses `depends_on: report: condition: service_healthy`. Both use `restart: unless-stopped`
   and `pull_policy: never` (images are local: a missing image fails with a clear error instead of a pull attempt).
6. A fixed project name (`name: exa-demo`), so the network and container names do not depend on the folder name.
7. The file mentions no path in the repo: it works from any folder.

### `deploy/README.md` (the steps)

8. Build the images in the repo (requirement 3), check them with `docker images | grep exa-demo`.
9. In a new folder: copy `deploy/compose.yaml` and `deploy/.env.example`, `cp .env.example .env` and set `EXA_API_KEY`.
10. `mkdir repo-reports && chmod a+rwx repo-reports` (report runs as uid `10001`; see `docker/README.md`).
11. Stop the sandbox and the repo's prod profile first (same port and names). Then `docker compose up -d`,
    `docker compose ps` (both `healthy`), `docker compose logs -f`, and `docker compose down` to stop.
12. Update: rebuild in the repo, then `docker compose up -d` in the deploy folder. Data in `repo-reports/` is kept.

## Acceptance criteria

1. In a new folder outside the repo, with only `compose.yaml`, `.env` and an empty `repo-reports/` (chmod a+rwx),
   `docker compose up -d` starts `exa-demo-search` and `exa-demo-report`. Both are `healthy` in `docker compose ps`.
   No `build:` runs, and no file from the repo is read.
2. `http://localhost:8000` shows the current webapp: `docker run --rm exa-demo-search ls /app/static/assets` lists the
   same hashed file names as `npm run build` in `webapp/dist/assets` from the same commit.
3. Without any `exa-demo-webapp` image (`docker rmi exa-demo-webapp`), `docker build -f docker/search.dockerfile .` still
   builds `exa-demo-search` with the SPA.
4. After start, `repo-reports/reports.db` exists with the tables `reports` and `output_schemas`
   (`sqlite3 -readonly repo-reports/reports.db .tables`).
5. A search with an output schema (e.g. the default `text_briefing`) in the webapp creates `repo-reports/000001/report.pdf`
   (6-digit id) and a row in `reports`. The PDF downloads from the webapp, and the search is shown in History.
6. Saving a custom output schema in the webapp adds a row to `output_schemas`. It is still listed after `docker compose down && docker compose up -d`.
7. Without `.env`, `docker compose up` stops with a clear error. Without write access on `repo-reports/`, `report`
   exits with the "check REPORTS_DIR and its permissions" message.
8. The Python test suites still pass (`uv run pytest` in `search/` and `report/`). No test changes: no Python code changes.

## Effect on the existing runs

`deploy/compose.yaml` is a separate file, used only in the deploy folder. The repo's `compose.yaml` keeps both of its ways to run:

| run | command (unchanged) | what changes |
|---|---|---|
| sandbox | `docker compose up -d` | nothing |
| prod profile in the repo | `docker compose --profile prod up -d --build search report` | `search` builds the SPA itself and no longer needs the `webapp` image. Image names get the tag `${IMAGE_TAG:-latest}`: same names as today when `IMAGE_TAG` is not set |
| `webapp` image | `docker compose --profile prod build webapp` | nothing; only built when named |

## Decisions (2026-12-30, answers to the open questions)

1. **Keep** the `webapp` service and `docker/webapp.dockerfile`, as an optional static nginx image for the SPA.
   `search` no longer uses it, so it is not a fallback for `search`: it can serve the SPA on its own (port 8080) if needed.
2. **Same machine** as the build, for now. That is why `pull_policy: never` works: the images exist only in the local
   Docker image store. On another machine they would have to be copied (`docker save` / `docker load`) or pulled from a
   registry, and built for that machine's CPU (an Apple silicon build is `arm64`; most servers are `amd64`). Out of scope here.
3. **Keep `127.0.0.1:8000`.** Only programs on the same machine can connect. `0.0.0.0` would open the port on every network
   interface: the LAN, a public Wi-Fi, or the internet if the host has a public IP. The app has no login, so anyone who
   reaches it could run searches on your Exa credits, and read every report and saved schema. On Linux, ports published by
   Docker also skip `ufw` firewall rules.
4. **Use `target-prod/`** (git-ignored, not part of the PR) for the acceptance tests: replace its `compose.yaml` with
   `deploy/compose.yaml`, its `.env` with one made from `deploy/.env.example`, and start from an empty `repo-reports/`.
