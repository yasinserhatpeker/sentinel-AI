---
slug: dashboard-redesign
title: Dashboard UI/UX redesign
author: Yasin Serhat Peker
area: platform
status: active
verification: full
created: 2026-12-04 17:17
updated: 2026-12-04 17:31
branches: feature/dashboard-redesign → main
---

# Dashboard UI/UX redesign

## Problem

The authenticated dashboard is a single 650-line `App.vue` that switches views through local
state. Views cannot be linked or reloaded, service and incident pages have no URL, and every
screen re-implements loading and error handling. The overview endpoint
`GET /api/telemetry/v1/overview/` takes about 21 seconds locally, and while it loads the page
shows `0 servis izleniyor` and zero counters, which reads as a real (and alarming) value.
Aggregate chart data arrives per instance and dimension, so the frontend cannot draw one
clear series per service. The screens list numbers but do not tell an operator, in one
sentence, whether the system is fine and what to look at first.

The approved visual direction is the clickable design canvas
<https://claude.ai/artifact/3ADs53HXzEikStBvJici3q>: an owl mascot that states system health
in one sentence, a dark "Sistem ritmi" band that draws request traffic like a heartbeat
(orange beat only for a deviating minute), list/detail incidents with a plain "Ne oldu?"
story, and experiments with a live timeline.

## Scope

**In:**

- Phase 0 — foundation:
  - `vue-router` with authenticated routes for overview, services, service detail
    (`/servisler/:name`), incidents, incident detail (`/olaylar/:id`) and experiments;
    unauthenticated `/`, `/login` and `/contact` keep their current behaviour.
  - Pinia stores for session/scope, overview, incidents and experiments, owning request
    lifecycle (`idle | loading | ready | empty | partial | error`).
  - Split `App.vue` into a shell, route views and shared components (owl status line,
    rhythm band, service rhythm card, status badge, evidence table, confirm dialog,
    skeletons, empty/error panels).
  - Backend: make the overview endpoint fast (target below 1 s locally on the demo data set)
    without changing its response contract; add a bounded, versioned time-bucketed series
    contract grouped by time and service (instances and dimensions folded) for charts.
  - Loading never renders fabricated zeros; unknown values render as a skeleton or `—`.
- Phase 1 — Genel durum (overview) and Olaylar (incidents) screens.
- Phase 2 — Servis detayı (service detail) and Deneyler (experiments) screens.
- Phase 3 — dark theme for the dashboard, mobile layouts, accessibility pass and a
  dismissible first-visit introduction.

**Out:**

- Login screen markup, styles and behaviour (no visual or behavioural change).
- Landing page "Erişim isteyin" CTA and the contact/access-request form.
- New detectors, new correlation logic, new LLM provider or prompt changes.
- Automatic remediation or any action taken on AI output.
- Local LLM hosting, fine-tuning, self-managed model serving.
- Committed migration files (model-state changes are recorded here only).
- English translation of the dashboard (dashboard stays Turkish unless decided otherwise).

**Existing behaviour preserved:**

- Login, refresh-cookie session restoration and logout API contracts; access JWT stays in
  memory only.
- `telemetry.v1`, `incidents.v1`, `incident-analysis.v1` and fault-experiment response
  shapes stay backward compatible; new fields are additive.
- Incident status transitions (`open → investigating → resolved`, `open → resolved`) and
  fault-injection isolation to local/demo environments.
- Every view keeps explicit environment, service and time scope.

## Acceptance criteria

Phase 0

- [ ] Frontend type-check and production build pass. → `auto:build`
- [ ] Frontend unit tests pass, including new router-guard and store lifecycle tests. → `auto:test`
- [ ] Backend tests pass, including overview-query and series-endpoint tests for scope
      filters, bounded range, malformed input and empty data. → `auto:test`
- [ ] Unauthenticated access to any dashboard route redirects to `/login` and returns to
      the requested route after sign-in. → `auto:test`
- [ ] `/servisler/:name` and `/olaylar/:id` load directly from a fresh tab and on reload;
      an unknown name or id shows a not-found state, not a blank page. → `manual:ui`
- [ ] Overview endpoint responds in under 1 s on the local demo data set; before/after
      timings and the query plan are recorded in `tasks.md`. → `manual:api`
- [ ] While overview data is loading, no counter or service count shows `0`. → `auto:test`
- [ ] Series endpoint returns at most one point per bucket per service, rejects ranges above
      the documented bound and never returns raw events or dimension values. → `auto:test`
- [ ] Login screen renders identically before and after (screenshot comparison). → `manual:ui`

Phase 1

- [ ] Overview shows the owl status sentence, the rhythm band and one rhythm card per
      service; a deviating minute is orange and links to the decision that flagged it. → `manual:ui`
- [ ] A service without recent data shows a grey dashed line and a "veri gelmiyor" label,
      never a flat zero line. → `auto:test`
- [ ] The owl sentence is produced by deterministic rules from overview data, not by an LLM. → `auto:test`
- [ ] Incidents list/detail shows "Ne oldu?", a chart with the observed normal range,
      an evidence table with event/decision IDs, detector and configuration version. → `manual:ui`
- [ ] AI suggestion is requested only on user action, is labelled advisory, and shows
      model/version, confidence and evidence references. → `manual:ui`
- [ ] Marking an incident resolved requires a confirmation dialog; cancel sends no request. → `auto:test`

Phase 2

- [ ] Service detail shows grouped series for the selected time range with explicit
      environment/service/time context. → `manual:ui`
- [ ] Experiments shows the form and a live timeline (started → detected → incident opened →
      result) plus the detector results table. → `manual:ui`
- [ ] Experiment creation remains limited to local/demo environments. → `auto:test`

Phase 3

- [ ] Dashboard dark theme uses only `@theme` tokens; text meets WCAG AA contrast in both
      themes. → `manual:ui`
- [ ] All screens are usable at 375 px width with no horizontal page scroll. → `manual:ui`
- [ ] All interactive elements are keyboard reachable with visible focus; charts have text
      alternatives; status never relies on colour alone; reduced motion stops the rhythm
      animation. → `manual:ui`
- [ ] First-visit introduction can be skipped and is not shown again on that browser. → `auto:test`

## Affected areas

| Area | Planned change |
|---|---|
| `frontend/package.json` | Add `vue-router` 4.6.5 and `pinia` 3.0.4 (exact versions). |
| `frontend/src/App.vue` | Becomes a thin shell; public pages and dashboard move to routes. |
| `frontend/src/router/`, `frontend/src/stores/` | New router, guards and Pinia stores. |
| `frontend/src/views/`, `frontend/src/components/` | Route views and shared dashboard components. |
| `frontend/src/telemetry/`, `frontend/src/analysis/` | Typed services/view models for overview, series, incidents, experiments. |
| `frontend/src/styles.css` | Dashboard tokens, dark theme; login rules unchanged. |
| `backend/demo/views.py`, `serializers.py`, `urls.py` | Faster overview query; new bounded series endpoint. |
| `backend/demo/tests/` | Overview and series tests. |

## Open questions

Resolved 2026-12-04 by the author:

1. Base branch: `feature/dashboard-redesign` branches from `feature/landing-design-refresh`
   after commit `f4402f7`; merge requests target `main` (current practice; `core-development`
   is stale).
2. Authenticated home is `/genel-durum`, with `/servisler`, `/servisler/:name`, `/olaylar`,
   `/olaylar/:id` and `/deneyler`; a signed-in visitor to `/` is redirected to `/genel-durum`.
3. The login markup moves verbatim from `App.vue` into a `LoginView` route component;
   markup, styles and behaviour stay identical, verified by before/after screenshots.
4. The `TelemetryAggregate` index was approved, then found unnecessary on measurement
   (2026-12-04): the rewritten query needs no new index and no model change.
5. Series data uses a new `GET /api/telemetry/v1/series/` endpoint.
6. The incident "normal range" is the observed p10–p90 of the preceding 60 minutes, labelled
   "gözlenen aralık".
7. Anomalies fold into service detail; the "Kullanım rehberi" view becomes the Phase 3
   first-visit introduction.
