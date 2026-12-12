---
slug: incident-signal-consistency
title: One status across screens and incident evidence that matches its finding
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-12-12 11:58
updated: 2026-12-12 14:10
---

# Tasks — One status across screens and incident evidence that matches its finding

## Phase 0 — Probe and gates

- [x] Read `.ai/` backend and frontend rules and the incident analysis code.
- [x] Confirm the pending gates in `design.md` with the user (spec approved 2026-12-12).
- [x] Record verification baselines: backend 435 tests OK, vue-tsc clean, Vitest 50 files / 219 tests.

## Phase 1 — Implement

- [x] `recovering` status in `views/overview.py` (open or investigating incident, no fresh
  deviation); `recovering_service_count`; contract `overview.v4` keeps every v3 field.
  Service page, service list, glyph and note read it.
- [x] Finding: rows that left zero (failed jobs 0 → 120) lead, then the largest change, then the
  score; additive `lead_metric`. The root ranking shared with the benchmarks is unchanged.
- [x] Healthy direction: evidence rows come from the stored `deviations`, which already keep
  only harmful changes. Readings without a comparison are listed apart.
- [x] Frontend: overview deviating figure counts recovering services, service sentence,
  incident chart opens on `lead_metric`, evidence table, severity reason line.
- [x] Titles: list row and detail heading use one helper (`incidentShortTitle`).
- [x] Check texts in the engine and in `REASONING_INSTRUCTION` name concrete checks and never
  ask for log or trace text. `use-baselines.ts` removed.
- [x] Data inventory: no new stored data. The added fields are computed on read.

## Decisions made during implementation

- AC2 order: by "left zero", then change, then score, so the finding and the table lead with
  the change a reader sees first. Pure score order buried failed jobs going from 0 to 120.
- AC4: the title is one frontend helper, not a backend field, so the list needs no language
  parameter. Notifications describe events (new, more severe, resolved) and name the same service.
- AC5: the severity reason is built in the frontend from the lead evidence row, in TR and EN.
- AC6: Sentinel does receive log metadata (kind and severity) as evidence, so the rule is "no
  step asks for data Sentinel cannot see". Guarded by a test over every check text.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| AC1 | `auto:test` | `test_settled_service_with_an_open_incident_is_recovering` |
| AC2 | `auto:test` | `test_a_signal_that_leaves_zero_leads_the_finding`; chart mapping in `IncidentMetricPanel.vue` |
| AC3 | `auto:test` | `sentinel-rules.test.ts` evidence rows |
| AC4 | `auto:test` | detail heading uses `incidentShortTitle`; live check matches list and detail |
| AC5 | `auto:test` | `sentinel-rules.test.ts` severity reason |
| AC6 | `auto:test` | `test_no_built_in_step_asks_for_logs_or_traces` |
| AC7 | `manual:ui` | partial: frontend checked live on the demo incident (title, reason, evidence). The backend parts need the api image rebuilt before they show live. |

- [x] Backend `manage.py test sentinel`: 436 tests OK.
- [x] `vue-tsc --noEmit` clean; Vitest 50 files, 219 tests passed.
- [ ] AC7 full check after the api image is rebuilt.
- [x] Confirm the commit trailer uses `Spec: incident-signal-consistency`.
