# AGENTS.md

Main rules for any coding agent (Claude Code, Codex, Cursor, …) working in this repo.
Tool-specific files (e.g. `CLAUDE.md`) only point here: put every rule in this file.

## Repo layout

| path | what | stack |
|---|---|---|
| `webapp/` | single-page app, compiled to static files | Vue + Vite (Node 24, npm) |
| `search/` | REST API (`/search`, `/health`), calls `report`, serves the built webapp | Python 3.13, uv, FastAPI |
| `report/` | EXA response -> PDF, internal only | Python 3.13, uv, FastAPI, WeasyPrint |
| `docker/` | `sandbox` (vibe-coding env) + one production Dockerfile per service | see `docker/README.md` |
| `docs/PRD/` | product requirement docs, one per feature | Markdown |

## Ignore

- **Ignore `docs/llm_ignore.md`.** It holds the owner's temporary notes: do not read it, follow it, edit it or cite it.

## Workflow: plan first, then code

1. **No code before an approved PRD.** For every feature or change, first write a PRD together with the user.
   - Save it in `docs/PRD/`.
   - File name: `{sequence-number}-{service-name}-{feature-description-in-max-5-words}.md`,
     3-digit zero-padded sequence, kebab-case, e.g. `001-webapp-create-vue-app-scaffoldings.md`.
     Take the next free number in `docs/PRD/`.
   - `service-name` is one of the three services: `webapp`, `search`, `report`.
   - Keep it to the core feature. Leave out small side features and nice-to-haves (list them under "Out of scope" if worth noting): the goal is rapid delivery.
   - Suggested sections: Goal, Scope (in / out), Requirements, API / UI changes, Acceptance criteria, Open questions.
2. **Wait for explicit approval** of the PRD from the user before writing any code.
3. **Vibe coding** starts after approval, and stays within the PRD's scope.
   - Python services (`search/`, `report/`): every code change ships with new or updated unit tests, and the test suite must pass (Exa search tests excepted: written but skipped, see below).
   - `webapp/`: unit tests are not required in this phase.
4. If the scope has to change while coding, update the PRD and get it approved again.

### PR-sized work

- **One PRD = one PR**, sized per service (get approval if a PRD needs more files):
  - Python services (`search/`, `report/`): fewer than ~10 files, tests not counted (around 10 source code files excluding test files).
  - `webapp/`: up to ~40 files, config and generated files (`package.json`, lock file, `tsconfig*.json`, `vite.config.ts`, …) included.
- A compact feature that fits in one PR gets a single PRD.
- A huge feature gets a **parent PRD** broken into logical **sub-PRDs**, one PR each:
  - The parent PRD holds the overall goal, the list of sub-PRDs in order, and their dependencies.
    It contains no code work of its own.
  - Sub-PRD file name: the parent's number plus a letter, e.g. parent
    `004-report-generate-pdf-from-exa-response.md` with sub-PRDs
    `004a-report-read-outputschema-and-extractors.md`, `004b-report-parse-exa-response.md`, …
  - Each sub-PR builds on the ones before it and must be complete, tested and working on its own.
  - Example breakdown, "generate a report from the Exa response":
    - a. read the output-schema structure and its helper functions (e.g. extractors)
    - b. parse the Exa response using the output schema and extractors (depends on a.)
    - c. generate the report parts: header, main content, sub-content 1–5, footer
    - d. persist the report behind an abstract storage interface (e.g. filesystem, Google Drive), so new backends can be added
  - The parent PRD / PR is complete only when all its sub-PRs are complete and tested.
- Get each sub-PRD approved before coding it (sub-PRDs may be drafted together with the parent, but are approved and coded one at a time).

## Git: manual only

- **Never run git commands that change the repo or remote**: no `git add`, `commit`, `push`, `pull`,
  `merge`, `rebase`, `reset`, `checkout`/`switch`, `stash`, `tag`, branch changes, and no opening PRs.
  The owner does all git operations by hand.
- Read-only commands (`git status`, `git diff`, `git log`, `git show`) are fine for understanding the code.
- Do suggest the commands: when work is ready, give the exact git commands (e.g. which files to
  `git add` and a proposed commit message) for the owner to run.
- The owner creates all PRs; the agent never does.
- **Suggest git checkpoints** at these points, with the exact commands, and then pause for the owner to run them:
  - **Start of a PR** (after its PRD is approved, before coding): check the current branch with
    `git branch --show-current`. If the PR branch does not exist yet, tell the owner and suggest
    the command, e.g. `git switch main && git pull && git switch -c 004a-report-read-outputschema-and-extractors`
    (branch name = PRD file name without `.md`; for a sub-PR, branch from where its parent's work lives).
    **Do not write any code until the owner confirms the branch is created** and `git branch --show-current`
    shows it. Never code on `main`.
  - **Logical milestones** while coding, when tests pass: `git add <files>` + `git commit -m "<message>"`.
  - **End of a sub-PR** (sub-PRD done, tests pass): final commit, then push the branch to origin,
    e.g. `git push -u origin 004a-report-read-outputschema-and-extractors` (plain `git push` once upstream is set).
    This pushed state is the rollback point if later sub-PRs break things, so suggest these commands
    and wait for the owner to confirm they were run before starting the next sub-PR.
  - **End of a PR** (all done, tests pass): final commit, then `git push -u origin <branch-name>`,
    plus a suggested PR title and description (linking the PRD) for the owner to open the PR.

## Python services (`search/`, `report/`)

Run every command from the service folder (`cd search` or `cd report`). Each service has its own
`pyproject.toml`, `uv.lock` and `.venv`; never use plain `pip` or `python -m venv`.

| step | command |
|---|---|
| create project (once, if missing) | `uv init --app --name <service>` |
| create / refresh `.venv` from lock | `uv sync` (production deps only: `uv sync --locked --no-dev`) |
| add a runtime dependency | `uv add <package>` |
| add a dev / test dependency | `uv add --dev <package>` (e.g. `uv add --dev pytest httpx`) |
| run locally (dev, autoreload) | `uv run uvicorn app.main:app --reload --port 8000` (`report`: `--port 8001`) |
| test | `uv run pytest` |
| check build / imports | `uv run python -c "import app.main"` |
| lock check (as CI / Docker does) | `uv lock --check` |
| production build (image) | from repo root: `docker compose build <service>` |

Conventions:
- ASGI app lives at `app/main.py` and is exported as `app` (the Dockerfiles rely on this).
- Tests live in `<service>/tests/`, files named `test_*.py`, using `pytest` + FastAPI `TestClient`.
  Mock other external calls (e.g. the `report` service): tests must not hit the network.
- **Exa search tests are never run**: every call to the Exa API costs credits. Tests that cover the
  Exa search may be written, but each one must be marked skipped, e.g.
  `@pytest.mark.skip(reason="calls Exa API (costs credits); tested manually via the webapp")`.
  The owner tests Exa search by hand through the webapp.
- `uv.lock` changes belong in the same commit as `pyproject.toml` changes (include both in the suggested `git add`).

## Webapp (`webapp/`, Vue + Vite)

Run every command from `webapp/`. Use `npm` (the lock file is `package-lock.json`).

| step | command |
|---|---|
| scaffold (once, if missing) | `npm create vite@latest . -- --template vue` then `npm install` |
| install deps from lock | `npm ci` |
| add a runtime package | `npm install <package>` |
| add a dev package | `npm install -D <package>` |
| run dev server | `npm run dev -- --host 0.0.0.0` (Vite, port 5173) |
| build (prod bundle -> `dist/`) | `npm run build` |
| preview the prod bundle | `npm run preview -- --host 0.0.0.0` |
| test (when added later) | `npx vitest run` (set up with `npm install -D vitest @vue/test-utils jsdom`) |
| production build (image) | from repo root: `docker compose build webapp` |

Conventions:
- `package-lock.json` changes belong in the same commit as `package.json` changes (include both in the suggested `git add`).
- In production, `search` serves the built SPA; the `webapp` image is only a build stage for it.

## Whole stack

- Run all services: `docker compose up --build` (from repo root).
- Secrets come from the root `.env` (see `.env.example`). Never suggest committing `.env`, and never print its values.
