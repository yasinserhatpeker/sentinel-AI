---
slug: codebase-cleanup
title: Clean up and reorganise the repository so a reader can follow it
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-12-05 09:56
updated: 2026-12-05 10:11
---

# Tasks — Clean up and reorganise the repository so a reader can follow it

## Phase 0 — Probe and gates

- [x] Read applicable rules and scan the repository.
- [x] Resolve open questions 1–5.
- [x] Record verification baselines (test counts, build, `makemigrations --check`).

## Phase 1 — Implement

- [x] Docs grouped into guides, telemetry, detection, incidents, project and history, with an index in `docs/README.md`.
- [x] 23 old specs archived; those with open items carry a dated closing note.
- [ ] Dead files and code removed with proof.
- [ ] Backend modules split into packages.
- [ ] Frontend grouped by area, CSS split.
- [ ] One agent rules file, README rewritten.

## Phase 2 — Verification record

Baseline (2026-12-05, `main` 700060c): backend 185 tests OK, frontend 90 tests OK,
`makemigrations --check --dry-run` in the running API reports "No changes detected".

| Criterion | Tag | Evidence |
|---|---|---|
| Phase 1 (docs, specs) | `manual:review` | Only Markdown and `.jsonl` moved; no relative link under `docs/` or `README.md` is broken (checked by script), 2026-12-05 |

### Removed items

| Item | Proof of no use |
|---|---|
| … | … |

- [ ] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: codebase-cleanup`.
