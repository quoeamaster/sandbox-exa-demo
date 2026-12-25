# 004 · report · Persist reports in a repo folder

- **Service:** `report` (infra only: compose, Dockerfile, env template; no Python code yet)
- **Status:** Approved
- **Type:** single PRD (one PR, ~5 files)
- **Depends on:** nothing. Prepares the storage location for the upcoming report-generation PRD(s).

## Goal

Reports written by the `report` service land on the host, under one root folder (the
*report repository*), one sub-folder per request: `repo-reports/{request-running-number}/`.
The same setting works in the sandbox (dev) and in the `prod` compose profile.

## Scope

**In**
- One host-side setting in `.env.example`, `REPORTS_HOST_DIR`, default `./repo-reports`
  (relative to the project root, where `compose.yaml` lives).
- `compose.yaml`: bind-mount `${REPORTS_HOST_DIR:-./repo-reports}` at the same container path,
  `/reports`, in both the `sandbox` and the `report` (prod) containers, and set `REPORTS_DIR=/reports`
  in both. The report service code will only ever read `REPORTS_DIR`.
- `docker/report.dockerfile`: create `/reports` owned by the `app` user, default `ENV REPORTS_DIR=/reports`.
- `.gitignore`: ignore the contents of `repo-reports/`, keep `repo-reports/.gitkeep`
  (replaces the old `report/output/` entry).
- `docker/README.md` (and a comment in `compose.yaml` / `.env.example`): document the one-time
  `chmod` of the reports folder (see "Folder permissions").

**Out** (later PRDs)
- Writing the files, and how `{request-running-number}` is generated (counter vs. timestamp,
  zero-padding, concurrency): part of the report-generation PRD.
- Abstract storage backends (Google Drive, …), retention / clean-up of old reports.
- Running `report` on the host without Docker (it will fall back to `REPORTS_DIR` or a code default,
  decided in the report PRD).

## Requirements

### Why two names
| name | where it is read | value |
|---|---|---|
| `REPORTS_HOST_DIR` | by Docker Compose (interpolation from root `.env`) | host path, default `./repo-reports` |
| `REPORTS_DIR` | by the report service, inside the container | always `/reports` |

Keeping the in-container path fixed means the service config is identical in sandbox and prod;
only the host path is configurable. Changing `REPORTS_HOST_DIR` to an absolute path outside the
repo also works in the sandbox, because it is a separate mount, not the `/workspace` mount.

### compose.yaml (sketch)
```yaml
sandbox:
  volumes:
    - ${REPORTS_HOST_DIR:-./repo-reports}:/reports
  environment:
    REPORTS_DIR: /reports
report:
  volumes:
    - ${REPORTS_HOST_DIR:-./repo-reports}:/reports
  environment:
    REPORTS_DIR: /reports
```

### Resulting layout
```
repo-reports/          <- REPORTS_HOST_DIR (host) = /reports = REPORTS_DIR (container)
  .gitkeep
  000001/              <- one folder per request (naming decided in the report PRD)
    report.pdf
```

### Folder permissions (one-time `chmod`, Linux and macOS)

**Why Linux and macOS differ.** A bind mount shares a host folder with a container.
- **Linux:** containers run on the host kernel, so the mount is the *same* folder and the kernel
  checks permissions by numeric user id. The prod `report` container runs as uid `10001`; your folder
  belongs to your user (typically uid `1000`) with mode `755`, so uid `10001` falls under "others",
  which can read but not write: the write fails with `Permission denied`.
- **macOS (Docker Desktop):** containers run in a Linux VM, and host folders reach the VM through a
  file-sharing layer (VirtioFS). That layer performs every access as the macOS user who runs Docker
  Desktop, whatever uid the container uses, so uid `10001` can write.
- The `sandbox` runs as user `dev` (uid `1000`): on macOS it can always write; on Linux it can write
  without the `chmod` when your host uid is also `1000` (the usual first user), otherwise it needs it too.

**Fix (both OSes, run once on the host, from the project root):**
```bash
chmod a+rwx repo-reports        # or the folder REPORTS_HOST_DIR points to
```
This opens the root folder for writing to any user; ownership is unchanged (no `chown`, no `sudo`).
On macOS it is not needed but harmless, so one instruction covers both.

Side effect on Linux: the per-request sub-folders the container creates belong to uid `10001`,
so your user can read them but not delete them. The report-generation PRD will create them
group/world-writable (e.g. `umask 0000` in the service) so you can clean them up without `sudo`.

## Acceptance criteria
- `docker compose config` and `docker compose --profile prod config` both show the
  `/reports` mount and `REPORTS_DIR=/reports`, with and without `REPORTS_HOST_DIR` in `.env`.
- In the sandbox, a file written to `/reports/x/test.txt` appears in `./repo-reports/x/` on the host.
- After the one-time `chmod`, in the prod `report` container (user `app`, uid 10001), the same write succeeds.
  **Deferred:** `report/` is not a Python service yet, so the prod image cannot be built; this check
  (and `docker compose --profile prod build report`) moves to the acceptance criteria of the first report PRD.
- `git status` does not show files created under `repo-reports/` (only `.gitkeep` is tracked).

## Decisions
- Folder permissions: documented one-time `chmod a+rwx` on the host, no `chown`, no change to the container user.
- Host-side variable name: `REPORTS_HOST_DIR`.

## Open questions
- None.
