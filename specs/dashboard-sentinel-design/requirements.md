---
slug: dashboard-sentinel-design
title: Apply the Sentinel design canvas to the dashboard
author: Yasin Serhat Peker
area: frontend
status: active
verification: full
created: 2026-12-04 21:32
updated: 2026-12-04 21:48
branches: feature/dashboard-sentinel-design → main
---

# Apply the Sentinel design canvas to the dashboard

## Problem

`dashboard-redesign` delivered the router, stores, overview and incidents screens from the
first canvas. The author has since approved a revised canvas,
<https://claude.ai/artifact/KuMidDcG88HhBarZAUq9PL> (boards: Genel durum, Olaylar, Servis
detayı, Deneyler). It changes the product voice and the visual language. The current
screens still show what the author marked as generic AI styling:

- "AI" labels instead of the owl's name.
- Status pills.
- Question-form section headings ("Ne oldu?").
- Large serif headings everywhere.
- Raw IDs in the first view.

The detection and advisory suggestion, the product's core value, also does not stand out.
Service detail and experiments are still the old screens.

## Scope

**In:**

- Shared visual language for every dashboard route:
  - Sidebar navigation with the owl mark and an open-incident count.
  - Rhythm glyphs instead of status pills: blue beat for normal, orange beat for slow or
    degraded, grey dashed line for silent.
  - Serif only for Sentinel's own sentences.
  - Visually hidden page `h1`s; no slogan or question headings.
  - Landing-style drift shapes on the Sentinel and rhythm panels.
  - Motion set:
    - Staggered rise on entry.
    - Owl breathe and blink.
    - Rhythm trace draw, sweep and live dot.
    - Card hover lift and sparkline redraw.
    - Sliding tab indicator.
    - Dialog pop.
    - Toast with timer.
  - All motion stops under `prefers-reduced-motion`.
- The owl is called **Sentinel** in all dashboard copy. "AI", "yapay zeka" and "Isolation
  Forest" do not appear in operator-facing copy. Technical fault names stay in English
  (High latency, Error burst, …).
- **Genel durum:**
  - Sentinel panel: rule-based status sentence, short context line and, when an open
    incident has a completed analysis, its first next step labelled "Önerisi".
  - Dark "Sistem ritmi" band with a qualitative row: Trafik, Hatalar, Yanıt süresi, Açık
    olay.
  - Service cards with a role line, glyph status, sparkline and a plain note.
- **Olaylar:**
  - Filter tabs and a list showing which incidents have a Sentinel suggestion.
  - Detail page layout:
    - Story paragraph.
    - Highlighted "Sentinel'in bulgusu" panel: detection time, plain explanation,
      deviation level in three steps, and agreement when more than one detector flagged
      the same minute.
    - Advisory suggestion with a progressive text reveal.
    - Metric chart with the observed normal range.
    - Plain evidence table: Ölçüm / Şimdi / Normalde / Değişim.
    - Collapsible "Karar kaydı" with decision IDs, detector, model and configuration
      versions.
    - Affected services.
    - Status actions with a confirmation dialog and toast.
- **Servis detayı:**
  - Service switcher.
  - Glyph status and role line.
  - Range tabs: 1 h, 6 h, 24 h.
  - Sentinel sentence.
  - Response-time, error and traffic charts with hover read-out and normal range.
  - Dependency chain from the overview `dependencies` data.
  - Recent incidents for the service.
  - Retires `/anomaliler`.
- **Deneyler:**
  - Fault cards for the eight existing fault types.
  - Service select.
  - Severity presets (Hafif / Orta / Güçlü), mapped to each fault's single parameter.
  - Duration presets within 15–600 s.
  - Local-only note.
  - Live run panel with Sentinel's sentence, a mini rhythm and step timeline.
  - Previous experiments with a plain detection outcome.
- Additive backend field: incident list items gain `analysis_status`
  (`null | pending | complete | failed`) so the list can show a suggestion marker without
  N detail calls.

**Out:**

- Login screen; landing "Erişim isteyin" CTA and contact form.
- Dashboard dark theme, 375 px layouts, accessibility pass and first-visit introduction.
  These stay in `dashboard-redesign` Phase 3.
- New detectors, correlation rules, LLM provider or prompt changes; automatic analysis
  requests.
- A reopen transition for resolved incidents, or any other incident state-machine change.
- Committed migration files; any model change.
- Invented data the backend does not provide. The canvas examples ("Ödeme sağlayıcısı",
  times, sentences) are illustrations; screens render real data or omit the element.

**Existing behaviour preserved:**

- `telemetry.v1` / `overview.v3`, `telemetry-series.v1`, `incidents.v1`,
  `incident-analysis.v1` and fault-experiment contracts. The only change is the one
  additive list field.
- Advisory suggestion is requested only on user action and stays labelled as a suggestion.
- Every decision stays traceable: IDs, detector, model and configuration versions remain
  reachable on the incident page under "Karar kaydı".
- Incident transitions (`open → investigating → resolved`, `open → resolved`) and
  confirmation before `resolved`.
- Experiment creation limited to `local`.
- Busy-provider message from `llm-provider-retry`.

## Acceptance criteria

- [x] Frontend type-check, production build and unit tests pass. → `auto:build`
- [x] Backend tests pass, including `analysis_status` on incident list items for none,
      pending, complete and failed. → `auto:test`
- [x] Operator-facing dashboard strings contain no "AI", "yapay zeka" or "Isolation
      Forest"; fault names render in English. → `auto:test`
- [x] Service status renders as a glyph plus text, never colour alone; a silent service is
      grey and dashed, never a flat zero line. → `auto:test`
- [x] Overview "Önerisi" appears only when an open incident has a completed analysis, and
      shows that analysis's first next step verbatim. → `auto:test`
- [x] Qualitative rhythm labels (Trafik, Hatalar, Yanıt süresi) come from documented rules
      over overview data. → `auto:test`
- [x] Deviation level maps score/threshold to three steps by a documented rule. → `auto:test`
- [x] Severity presets map to valid parameters for all eight fault types and the request
      passes server validation. → `auto:test`
- [x] Status change shows a toast; "Geri al" within the window sends no request; after the
      window exactly one request is sent. → `auto:test`
- [x] `/anomaliler` redirects to the matching service detail. → `auto:test`
- [ ] With reduced motion enabled, no animation or transition runs. → `manual:ui`
- [x] Signed-in visual check of all four screens against the canvas, at 1440 px and
      1024 px. → `manual:ui`
- [x] Login renders identically before and after. → `manual:ui`

## Affected areas

| Area | Planned change |
|---|---|
| `frontend/src/views/DashboardLayout.vue` | Sidebar navigation, owl mark, open-incident count. |
| `frontend/src/views/OverviewView.vue` | Sentinel panel, rhythm band row, service cards. |
| `frontend/src/views/IncidentsView.vue`, `components/IncidentWorkspace.vue` | Tabs, list markers, detail layout, toast and undo. |
| `frontend/src/views/ServiceDetailView.vue` | Rebuilt per canvas; absorbs `AnomaliesView.vue`. |
| `frontend/src/views/ExperimentsView.vue` | Fault cards, presets, live run panel. |
| `frontend/src/components/dashboard/` | `StatusGlyph`, `SentinelPanel`, `DriftShapes`, `SegmentedTabs`, `UndoToast`, `HoverChart`; restyle existing ones. |
| `frontend/src/telemetry/`, `frontend/src/analysis/` | Rule modules: service roles, rhythm labels, deviation level, fault presets, copy. |
| `frontend/src/router/index.ts` | `/anomaliler` redirect. |
| `frontend/src/styles.css` | Motion keyframes and drift-shape tokens; login rules untouched. |
| `backend/demo/views.py` | `analysis_status` on incident list items (annotated, no N+1). |
| `backend/demo/tests/` | List-field tests. |

## Open questions

Resolved 2026-12-04 by the author (all proposals approved as written):

1. This spec takes over `dashboard-redesign` Phase 2 (service detail, experiments); that
   spec's Phase 3 stays there.
2. "İncelemeye al" is held client-side for 5 s with "Geri al"; route leave flushes it.
   `resolved` sends right after its confirmation dialog, without undo. The dialog does not
   mention reopening.
3. Service role lines are a fixed frontend map for the five demo services.
4. Experiment severity uses Hafif / Orta / Güçlü presets only; free numeric inputs go away.
5. The experiment step reads "Öneri istenebilir"; analysis is never automatic.
