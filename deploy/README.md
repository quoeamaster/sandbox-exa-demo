# standalone deploy

Run the app from the two built images, `exa-demo-search` and `exa-demo-report`, in a folder **outside** this repo.
That folder needs no source code: only `compose.yaml`, `.env` and `repo-reports/` (PRD 013).

```
<deploy folder>/                  e.g. ~/exa-demo
├── compose.yaml                  copy of deploy/compose.yaml: images only, no build
├── .env                          from deploy/.env.example: EXA_API_KEY
└── repo-reports/                 created once, chmod a+rwx
    ├── reports.db                created by report at start: tables reports + output_schemas
    └── 000001/report.pdf         one folder per report, 6-digit id
```

The deploy runs on the machine where the images are built: they exist only in the local Docker image store
(`pull_policy: never`). Another machine would need `docker save` / `docker load` or a registry, and an image built for its CPU.

## 1. build the images (in the repo)

```bash
cd <path-to-repo>
docker compose --profile prod build search report            # tag: latest
# or a release:  IMAGE_TAG=v0.1.0 docker compose --profile prod build search report
docker images | grep exa-demo                                # exa-demo-search and exa-demo-report
```

`exa-demo-search` builds the webapp itself from `webapp/`, so it always holds the SPA of the same commit.

## 2. set up the deploy folder (once)

```bash
mkdir -p ~/exa-demo && cd ~/exa-demo
cp <path-to-repo>/deploy/compose.yaml <path-to-repo>/deploy/.env.example .
cp .env.example .env                                         # then set EXA_API_KEY (and IMAGE_TAG, if not latest)
mkdir repo-reports && chmod a+rwx repo-reports               # report runs as uid 10001 (see docker/README.md)
```

## 3. run

First stop the repo's sandbox and prod profile (`docker compose down` in the repo): they use the same port and container names.

```bash
docker compose up -d          # http://localhost:8000
docker compose ps             # both services: healthy
docker compose logs -f        # follow the logs
docker compose down           # stop; repo-reports/ is kept
```

Check the data:

```bash
sqlite3 -readonly repo-reports/reports.db .tables            # output_schemas  reports
ls repo-reports/                                             # 000001/ ... after the first report
```

## 4. update

Rebuild the images in the repo (step 1), then in the deploy folder:

```bash
docker compose up -d          # recreates the containers from the new images; repo-reports/ is kept
```

To go back to an earlier release, set `IMAGE_TAG` in `.env` to its tag and run `docker compose up -d` again.

## troubleshooting

| symptom | cause / fix |
|---|---|
| `env file .env not found` | create `.env` from `.env.example` |
| `pull access denied` / `No such image` | the images are not built on this machine, or `IMAGE_TAG` names a tag that was not built: step 1 |
| `report` exits, log says *check REPORTS_DIR and its permissions* | `chmod a+rwx repo-reports` |
| `port is already allocated` | the sandbox or the repo's prod profile is still running |
| `container name ... is already in use` | same: `docker compose down` in the repo |
