---
slug: ci-cd-pipeline
title: A working CI pipeline for core-development and main
author: Yasin Serhat Peker
area: ci
status: active
verification: full
created: 2026-12-06 10:57
updated: 2026-12-06 11:01
branches: chore/ci-cd-pipeline → core-development
---

# A working CI pipeline for core-development and main

## Problem

The repository has one workflow, `.github/workflows/local-runtime-ci.yml`, from October.
It no longer covers how the project is built and changed:

- It runs only for `core-development`. Pull requests to `main` (every PR since #25) ran
  no checks at all.
- It runs the Django tests against Postgres inside the stack, where the source has no
  migrations, so the tables are never created. The run on 2026-12-06 failed with 211 of
  251 tests erroring on `relation "demo_workspace" does not exist`.
- It starts all 23 Compose services just to run the Django tests, inside a 15-minute
  limit.
- The frontend unit tests (`vitest`, 141 tests) and the demo-service tests
  (`demo-services/common`) never run in CI.
- No check is required before merging into `core-development`.

From 2026-12-06 the workflow is `feature/…`, `fix/…` and `chore/…` branches → PR to
`core-development` → merge into `main` when the user decides.

## Scope

**In:**

- One CI workflow for pull requests and pushes on `core-development` and `main`, with
  separate parallel jobs:
  - **Backend:** Django tests on SQLite (`config.test_settings`) and the demo-service
    unit tests, on Python 3.13 with a pip cache.
  - **Frontend:** `npm ci`, `vitest`, `vue-tsc` typecheck and the Vite build, on Node 22
    with an npm cache.
  - **Runtime smoke:** whitespace check, Compose config validation, image build, start
    the stack with `--wait`, call the API once, logs on failure, cleanup always.
- Required status checks on `core-development` and `main` (open question 2).
- `CLAUDE.md` Git section: `chore/<topic>` branches alongside `feature/` and `fix/`.
- `.gitignore` ignores iCloud conflict copies (`file 2.py`), which the synced Desktop
  folder keeps creating (user, 2026-12-06).

**Out:**

- CD: publishing images or deploying to a server, staging or production. The application
  will go live later, and delivery gets its own spec then (user, 2026-12-06 10:59).
- New secrets or third-party services. Tests never call the LLM provider or external
  datasets.
- Lint or format tools the project does not use today.
- Merging `core-development` into `main` automatically.

**Existing behaviour preserved:**

- CI uses only synthetic values from `.env.example`.
- Superseded runs on the same ref are cancelled.
- Compose resources are always removed after the smoke job.

## Acceptance criteria

- [ ] A PR to `core-development` and a PR to `main` each run the backend, frontend and runtime smoke jobs → `manual:ci`
- [ ] The backend job runs the Django suite on SQLite and the demo-service tests, and fails when a test fails → `manual:ci`
- [ ] The frontend job runs `vitest`, `vue-tsc` and the build, and fails when any of them fails → `manual:ci`
- [ ] The runtime smoke job builds the images, brings the stack up healthy, gets a response from the API, prints logs on failure and always cleans up → `manual:ci`
- [ ] The workflow uses no secret and only `contents: read` → `manual:doc`
- [ ] The three CI jobs are required checks on `core-development` and `main` → `manual:ci`
- [ ] Workflow YAML is valid (`actionlint` or a dry parse) → `auto:check`

## Affected areas

| Area | Planned change |
|---|---|
| `.github/workflows/local-runtime-ci.yml` | Replaced by `ci.yml` |
| GitHub branch settings | Required checks on `core-development` and `main` |
| `CLAUDE.md`, `README.md` | `chore/` branches, CI section |
| `.gitignore` | iCloud conflict copies |

## Open questions

1. ~~What "CD" delivers.~~ Resolved 2026-12-06 10:59: no CD for now. Going live is a
   later spec.
2. ~~Required checks.~~ Resolved 2026-12-06 11:00: approved as recommended. Recommendation was: I set them with `gh api` after you approve, on
   `core-development` (new protection) and `main` (added to the existing review rule).
   You can also set them yourself under Settings → Branches.
3. ~~When the smoke job runs.~~ Resolved 2026-12-06 11:00: every PR, as recommended. Recommendation was: run it on every PR like
   the other jobs. The alternative is running it only on PRs to `main`, which is faster
   but would catch a broken stack later.
