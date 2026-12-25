# 005 · report · Generate PDF from Exa response (parent)

- **Service:** `report` (Python 3.13, FastAPI, WeasyPrint)
- **Status:** Approved
- **Type:** parent PRD, no code of its own; one PR per sub-PRD
- **Depends on:** `004-report-persist-reports-in-repo-folder` (`REPORTS_DIR`)

## Goal

Turn an Exa search response into a styled PDF, stored under `REPORTS_DIR/{request-running-number}/`.

## Sub-PRDs, in order

| # | delivers | depends on |
|---|---|---|
| `005a-report-create-visual-style-template` | service scaffold, design tokens, stylesheet, chart helper, sample PDF | none |
| `005b` parse Exa response | output schema + extractors -> a typed report model | none (coded after a) |
| `005c` compose report | report model -> header, main content, sub-contents, footer -> PDF; the endpoint `search` calls | a, b |
| `005d` persist report | abstract storage interface, filesystem backend, running number | c |

Only 005a is drafted. File names and scope of b to d are settled when each is drafted.

## Why styling is a sub-PR, and why it goes first

- It has no value alone: its only consumer is 005c. It shares this goal, so it is not a separate feature.
- It needs no Exa data, so it can be judged by eye with sample content, at no API cost.
- It proves the riskiest technical part early: WeasyPrint, native libraries and fonts in the Docker image.
- 005c then only fills in templates; layout debates do not mix with parsing bugs.

## Acceptance criteria

- All sub-PRs are merged and their tests pass.
- A search response sent to `report` produces a styled PDF in `REPORTS_DIR`.
