---
slug: interactive-overview
title: An overview that narrows as you select and compares a chosen range with normal
author: Yasin Serhat Peker
area: frontend
status: draft
created: 2026-12-12 15:05
updated: 2026-12-12 15:05
---

# Tasks — An overview that narrows as you select and compares a chosen range with normal

## Phase 0 — Probe and gates

- [ ] Read `.ai/` backend and frontend rules.
- [ ] Answer the open questions in `requirements.md` with the user.
- [ ] Confirm the pending gates in `design.md` with the user.
- [ ] Record verification baselines (backend suite, vue-tsc, Vitest).

## Phase 1 — Backend

- [ ] `range-compare.v1` endpoint with scope and range validation.
- [ ] Range reduction of feature windows and the shared deviation rules.
- [ ] Overlapping incident ids.
- [ ] Tests for scope, validation, harmful direction and missing history.

## Phase 2 — Frontend

- [ ] Selection composable with address sync and validation.
- [ ] Service selection narrows figures, chart and table; clearing chip.
- [ ] Range brush and keyboard controls.
- [ ] Comparison panel with links to service page and incident.
- [ ] Service page opens on `baslangic` and `bitis`.
- [ ] TR and EN copy without semicolons or label colons.

## Phase 3 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| AC1–AC6 | `auto:test` | pending |
| AC7 | `manual:ui` | pending |

- [ ] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: interactive-overview`.
