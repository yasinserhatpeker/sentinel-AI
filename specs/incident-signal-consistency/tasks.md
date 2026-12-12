---
slug: incident-signal-consistency
title: One status across screens and incident evidence that matches its finding
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-12-12 11:58
updated: 2026-12-12 12:40
---

# Tasks — One status across screens and incident evidence that matches its finding

## Phase 0 — Probe and gates

- [ ] Read `.ai/` backend and frontend rules and the incident analysis code.
- [ ] Confirm the pending gates in `design.md` with the user.
- [ ] Record verification baselines (backend suite, vue-tsc, vitest).

## Phase 1 — Implement

- [ ] Shared service status helper with `recovering`; overview `v4`; service detail and list use it.
- [ ] Incident detail: stored deviations, `lead_metric`, `severity_reason`, single `title`.
- [ ] Unhealthy direction per feature field.
- [ ] Frontend: overview figures and sentence, service sentence, chart on `lead_metric`, evidence table, titles.
- [ ] Suggestion prompt and output filter.
- [ ] Data inventory update if the payload gains fields.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| AC1–AC6 | `auto:test` | pending |
| AC7 | `manual:ui` | pending |

- [ ] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: incident-signal-consistency`.
