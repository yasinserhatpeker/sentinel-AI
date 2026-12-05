---
slug: dashboard-sentinel-design
title: Apply the Sentinel design canvas to the dashboard
author: Yasin Serhat Peker
area: frontend
status: done
created: 2026-12-04 21:32
updated: 2026-12-05 10:09
---

# Tasks — Apply the Sentinel design canvas to the dashboard

## Phase 0 — Probe and gates

- [x] Read applicable rules and the `dashboard-redesign` spec.
- [x] Probe incident list/detail payloads, overview dependencies, fault validation and decision severity.
- [x] Resolve open questions and confirm the mutation gate (2026-12-04).
- [x] Record baselines (2026-12-04): frontend build OK and 38/38 tests; backend `demo.tests` 163 OK; login files untouched (checked by diff).

## Phase 1 — Implement

- [x] Backend: `analysis_status` on incident list items, with tests.
- [x] Shared: motion keyframes, `DriftShapes`, `StatusGlyph`, `SentinelPanel`, `SegmentedTabs`, `UndoToast`, `HoverChart`; restyle `RhythmBand`, `ServiceRhythmCard`, `ConfirmDialog`.
- [x] Rule modules with tests: copy, service roles, rhythm labels, deviation level, detector agreement, fault presets.
- [x] Layout: sidebar, owl mark, open-incident count, account block.
- [x] Genel durum per canvas.
- [x] Olaylar per canvas, including held status change and undo.
- [x] Servis detayı per canvas; `/anomaliler` redirect; retire `AnomaliesView.vue`.
- [x] Deneyler per canvas.
- [x] Mark `dashboard-redesign` Phase 2 tasks as moved here.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Frontend type-check, build, unit tests | `auto:build` | `npm run build` OK; `npx vitest run` 19 files, 69 tests passed, 2026-12-04 21:48 |
| Backend tests incl. `analysis_status` | `auto:test` | isolated Docker `manage.py test demo.tests` 164 OK (163 + 1), 2026-12-04 21:36 |
| No "AI" / "yapay zeka" / "Isolation Forest"; English fault names | `auto:test` | `views/sentinel-copy.test.ts` passed, 2026-12-04 |
| Glyph plus text; silent is grey dashed | `auto:test` | `telemetry/service-view.test.ts` passed, 2026-12-04 |
| Overview "Önerisi" rule | `auto:test` | `analysis/sentinel-rules.test.ts` passed, 2026-12-04 |
| Rhythm label rules | `auto:test` | `telemetry/service-view.test.ts` passed, 2026-12-04 |
| Deviation level rule | `auto:test` | `analysis/sentinel-rules.test.ts` passed, 2026-12-04 |
| Severity presets valid for all eight faults | `auto:test` | `analysis/fault-presets.test.ts` passed, 2026-12-04 |
| Held status change and undo | `auto:test` | `analysis/sentinel-rules.test.ts` (held status change) passed, 2026-12-04 |
| `/anomaliler` redirect | `auto:test` | `router/access.test.ts` passed, 2026-12-04 |
| Reduced motion stops all animation | `manual:ui` | pending: signed-in browser check |
| Four screens vs canvas at 1440 / 1024 px | `manual:ui` | Signed-in visual check by the author: no issues, 2026-12-04 |
| Login unchanged | `manual:ui` | `LoginView.vue` and login CSS rules have no diff on this branch; login screenshot matches, 2026-12-04 |

- [x] Record every automatic command result.
- [x] Confirm the commit trailer uses `Spec: dashboard-sentinel-design`.

## Closing note — 2026-12-05

Closed during `codebase-cleanup` with open items. The delivered work is merged and later specs built on it. These items were not pursued further.

Open when closed:

- With reduced motion enabled, no animation or transition runs. → `manual:ui`
