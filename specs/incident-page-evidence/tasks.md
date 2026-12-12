---
slug: incident-page-evidence
title: Incident page evidence - what changed before, what is different, what happened
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-12-12 16:28
updated: 2026-12-12 16:45
---

# Tasks - Incident page evidence - what changed before, what is different, what happened

## Phase 0 - Probe and gates

- [x] Read applicable rules and reference implementation.
- [x] Record all blocking decisions in `design.md`.
- [x] Resolve open questions (approved as proposed on 2026-12-12).
- [x] Record verification baselines before the first change: `vue-tsc` OK, `vitest` 50 files / 219 tests, backend 436 tests OK.

## Phase 1 - Implement

- [x] T1 - Release sentences in the "Deviation" section from `context.deployments`, TR and EN (AC1, AC8).
- [x] T2 - `markers` prop on `MetricChart.vue`, release times from `IncidentMetricPanel.vue`, text alternative (AC2).
- [x] T3 - Plain-sentence timeline copy in `incident-timeline.ts` and a visible "What happened" sub-block (AC7, AC8).
- [x] T4 - Difference helper and `IncidentDifferenceView`, route, tests for ranking, short windows, retention and scope (AC3, AC4, AC6).
- [x] T5 - Similar-incident helper and `IncidentSimilarView`, route, tests for matching, ordering, self-exclusion and scope (AC5, AC6).
- [x] T6 - Contract types and lazy-loaded "What is different" and "Similar past incidents" blocks with loading, empty, short-window and not-retained states (AC3, AC4, AC5, AC8).
- [x] T7 - API contract docs for `incident-difference.v1` and `incident-similar.v1`.
- [x] T8 - Manual check on a demo release incident in light Turkish and dark English (AC10).

## Phase 2 - Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| AC1-AC8 | `auto:test` | `tests/incidents/test_incident_page_evidence.py` (10 tests), `frontend/tests/incidents/evidence-copy.test.ts`, `incident-timeline.test.ts` |
| AC9 | `auto:check` | 2026-12-12: `vue-tsc` OK, `vitest` 51 files / 228 tests, backend 446 tests OK |
| AC10 | `manual:ui` | 2026-12-12, api rebuilt from this branch: payments-api incident in light Turkish and dark English. Releases block hidden (no release), "Ne oldu" timeline in plain sentences, "Ne farklı" shows the nothing-stands-out sentence (demo records all carry release `demo` and one record type, checked in the api shell), "Benzer geçmiş olaylar" lists 3 earlier payments-api incidents and each link opens that incident. A row-producing release incident was not seeded. |

- [x] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: incident-page-evidence`.
