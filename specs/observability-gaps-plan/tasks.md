---
slug: observability-gaps-plan
title: Closing the gaps an observability buyer asks about, starting with alert rules and paging
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-12-12 12:05
updated: 2026-12-12 12:40
---

# Tasks — Closing the gaps an observability buyer asks about, starting with alert rules and paging

## Phase 0 — Probe and gates

- [ ] Agree the roadmap order and phase 1 with the user (open question 1).
- [ ] Read `.ai/` rules, notification dispatch and the per-minute pipeline.
- [ ] Confirm the pending gates in `design.md`.
- [ ] Record verification baselines.

## Phase 1 — Implement

- [ ] `AlertRule` model, API, validation, audit.
- [ ] Rule evaluation in the per-minute pipeline; rule decisions attach to incidents.
- [ ] `MaintenanceWindow` model, API, dispatch check, timeline event.
- [ ] E-mail and webhook channels with signing, retries and a test action.
- [ ] Settings screens and incident source label.
- [ ] Data inventory, retention and webhook contract docs.
- [ ] Open a spec for roadmap piece 2 when phase 1 is done.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| AC1–AC4 | `auto:test` | pending |
| AC5 | `manual:ui` | pending |

- [ ] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: observability-gaps-plan`.
