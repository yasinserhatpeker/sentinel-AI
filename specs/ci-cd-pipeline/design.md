---
slug: ci-cd-pipeline
title: A working CI pipeline for core-development and main
author: Yasin Serhat Peker
area: ci
status: active
created: 2026-12-06 10:57
updated: 2026-12-06 11:01
---

# Design — A working CI pipeline for core-development and main

## Approach

### `ci.yml` (replaces `local-runtime-ci.yml`)

- **Triggers:** `pull_request` and `push` on `core-development` and `main`, plus `workflow_dispatch`.
- **Permissions:** `contents: read`.
- **Concurrency:** `ci-${{ github.ref }}`, cancel in progress.

**Jobs** (run in parallel):

| Job | Steps | Limit |
|---|---|---|
| `backend` | checkout → `setup-python` 3.13 with pip cache on `backend/requirements.txt` → `pip install -r backend/requirements.txt` → `python manage.py test demo --settings=config.test_settings` (SQLite, no migrations, as in README) → `PYTHONPATH=demo-services python -m unittest common.test_fault common.test_telemetry` | 10 min |
| `frontend` | checkout → `setup-node` 22 with npm cache on `frontend/package-lock.json` → `npm ci` → `npm test` → `npm run build` (vue-tsc + Vite) | 10 min |
| `runtime-smoke` | checkout (full history) → `git diff --check` against the base (kept from today) → `docker compose --env-file .env.example config -q` → `up --detach --build --wait` → API answers on `http://localhost:8000/api/` with a non-5xx status → logs on failure → `down --volumes --remove-orphans` always | 25 min |

The Django suite moves from Postgres-in-Compose to the SQLite settings the README and
local checks already use. The Postgres path is still exercised by the smoke job, which
starts the real stack with the generated local migrations.

### Required checks (approved 2026-12-06 11:00)

- `core-development`: new branch protection with required status checks `backend`,
  `frontend` and `runtime-smoke`, branches up to date not required. No review count is
  added, because the owner merges their own PRs there.
- `main`: the same three checks added to the existing protection. The existing review
  rule (1 approval, code owners, stale dismissal) stays as it is.

### Docs

- `CLAUDE.md` Git section: `feature/<topic>`, `fix/<topic>` and `chore/<topic>` branches
  from `core-development`.
- `README.md`: a short CI section naming the workflow, its three jobs and the commands they run.

## Blocking decisions

### Data ownership and retention

- Status: `not_applicable: no application data and nothing is published`

### Authentication and query visibility

- Status: `confirmed: only GITHUB_TOKEN with contents: read. No repository secret is added`

### Mutation, audit and logging

- Status: `confirmed: branch protection changes are made with gh api only after approval and are visible in the repository settings audit log`

### Telemetry contract and privacy

- Status: `not_applicable: CI uses .env.example synthetic values. Tests never reach the LLM provider (no key in CI) or external datasets`

### Operational safety

- Status: `confirmed: CI creates no persistent remote resources. Rollback is a revert of the workflow file and removing the protection rule`

## Probe findings

- `.github/workflows/local-runtime-ci.yml` — triggers only on `core-development`. Runs
  the full stack and `manage.py test demo` on Postgres, then the frontend build. No
  `vitest` and no demo-service tests. The run started by the `core-development`
  fast-forward on 2026-12-06 (47625154214) failed: the stack came up, then 211 of 251
  Django tests errored with `relation "demo_workspace" does not exist`, because `/app`
  has no migrations and the test database gets no tables. SQLite test settings (migrations
  off, tables created from models) avoid this.
- `main` has protection (1 review, code owners). `core-development` has none.
- `backend/Dockerfile` uses `python:3.13-slim`. `frontend/Dockerfile` uses `node:22-alpine`
  and runs the Vite dev server. `frontend/package-lock.json` exists.
- `backend/config/test_settings.py` uses SQLite in memory with migrations off.
- `demo-services/common/test_fault.py` and `test_telemetry.py` exist.
- Archived spec `2026-10-18-ci-pipeline` decided CI only with no deployment. This spec
  keeps that.

## Rejected alternatives

| Option | Why not |
|---|---|
| Keep one job that starts the full stack for everything | Slow, and one failure hides the others. Parallel jobs report each area on its own |
| CD now (image publishing or deploy) | Not needed until the application goes live (user, 10:59) |
| Merge `core-development` into `main` automatically | The user merges into `main` by hand |

## API and data contract

- None.

## Impact analysis

- Changed: the GitHub Actions workflow, branch protection, `CLAUDE.md`, `README.md`.
- Possibly affected: merge speed. PRs wait for three checks. The smoke job is the slowest.
- Risk: the smoke job may be flaky on a shared runner (health waits). Its timeout and
  logs on failure make a failure easy to read.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-06 | PRs target `core-development`, `main` is merged by the user (user, 10:50) | Restores the integration branch flow |
| 2026-12-06 | No CD for now (user, 10:59) | The application goes live later, delivery gets its own spec |

## Rules consulted

- `CLAUDE.md`
- `specs/README.md`
- `specs/archive/2026-10-18-ci-pipeline/`
