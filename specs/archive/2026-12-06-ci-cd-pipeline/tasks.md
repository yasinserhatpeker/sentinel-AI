---
slug: ci-cd-pipeline
title: A working CI pipeline for core-development and main
author: Yasin Serhat Peker
area: ci
status: done
created: 2026-12-06 10:57
updated: 2026-12-06 11:30
---

# Tasks — A working CI pipeline for core-development and main

## Phase 0 — Probe and gates

- [x] Read applicable rules, the current workflow and the archived ci-pipeline spec.
- [x] Record blocking decisions in `design.md`.
- [x] Record the baseline: run 47625154214 on `core-development` (2026-12-06 10:58) failed, 211 of 251 Django tests errored (`relation "demo_workspace" does not exist`), the frontend build was skipped.
- [x] Resolve open questions with the user (1: no CD, 10:59. 2 and 3: approved as recommended, 11:00).

## Phase 1 — Implement

- [x] `ci.yml` with `backend`, `frontend` and `runtime-smoke` jobs, remove `local-runtime-ci.yml`.
- [x] Validate the workflow locally (`actionlint` is not installed, so a YAML parse checks triggers, permissions, jobs and timeouts).
- [x] `CLAUDE.md` `chore/` branches and `README.md` CI section.
- [x] `.gitignore` patterns for iCloud conflict copies, checked with two test files (ignored) and `git ls-files -ci` (no tracked file matches).
- [x] After the PR runs green: required checks on `core-development` and `main` (with approval).

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| PRs to both branches run three jobs | `manual:ci` | 2026-12-06 PR #45 to `core-development` (run 47626914073) and PR #46 to `main` (runs 47627287320, 47627367692): backend, frontend and runtime-smoke all passed. Push runs at `0ef136a` passed on `main` (47627783359) and `core-development` (47627864862) |
| Backend job | `manual:ci` | 2026-12-06 11:10 same commands in a clean `python:3.13-slim` container: Django 251 OK, demo services 14 OK. GitHub: passed in 58 s and 55 s on PR #46 |
| Frontend job | `manual:ci` | 2026-12-06 11:10 same commands in a clean `node:22` container: `npm ci` OK, 141 tests passed, build passed. GitHub: passed in 30 s and 28 s on PR #46 |
| Runtime smoke job | `manual:ci` | 2026-12-06 run 47626495216: stack up, API healthy, dashboard check failed 0.1 s after the Vite container started (`connection reset`). Fixed with the same bounded retry as the API, checked against the local stack. GitHub: passed in 2 m 2 s and 2 m 41 s on PR #46 |
| No secrets, read-only token | `manual:doc` | `ci.yml` has `permissions: contents: read` and no `secrets.` reference. Jobs load only `.env.example` |
| Required checks | `manual:ci` | 2026-12-06 11:30 `gh api` reads `backend`, `frontend`, `runtime-smoke` as required on `main` and `core-development`. On `main` only `required_status_checks` changed, the review rule stays. `core-development` has new protection without a review count, force push and deletion blocked |
| Workflow YAML valid | `auto:check` | 2026-12-06 11:01 `yaml.safe_load` parse: push and pull_request on `core-development` and `main`, `contents: read`, jobs backend (10 min), frontend (10 min), runtime-smoke (25 min). No trailing whitespace |

- [x] Record every automatic command result.
- [x] Confirm the commit trailer uses `Spec: ci-cd-pipeline`.
