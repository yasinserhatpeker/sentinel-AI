---
slug: presentation-ux-improvements
title: Plain incident suggestions, a calmer incident list, live detection notice, spread diagram, accessibility and yesterday comparison
author: Yasin Serhat Peker
area: frontend
status: active
verification: full
created: 2026-12-05 14:35
updated: 2026-12-09 14:45
branches: feature/presentation-ux-improvements → main
---

# Plain incident suggestions, a calmer incident list, live detection notice, spread diagram, accessibility and yesterday comparison

## Problem

The dashboard is shown at the thesis presentation on 10 December 2026. Six problems show up first:

1. **Aliases and hedging leak into the incident suggestion.**
   - The provider sometimes writes a service alias with a capital letter (`Service_4`). Alias restoration only matches lowercase `service_N`, so the alias reaches the screen.
   - The prompt asks the provider to "state uncertainty" and never claim a definitive diagnosis. The text therefore comes back formal and hedged ("işaret etmektedir… kesin bir neden belirlenememekle birlikte"). This repeats the disclaimers that were removed from the interface.
2. **The incident list opens on "Tümü" with 83 entries.** Incidents from days ago sit at the same level as today's.
3. **Nothing connects an experiment to its detection.** The moment Sentinel catches an injected fault is visible only on the Deneyler page, and only if someone is watching it.
4. **"4 servise yayıldı" is only text.** The correlation idea needs a picture.
5. **No accessibility check has been done.** Dark-theme contrast, keyboard reach and focus rings have never been verified.
6. **Service charts have no reference.** There is nothing to compare today's line against.

## Scope

**In:**

1. **Backend analysis.**
   - Restore service and deployment aliases case-insensitively when a result is written.
   - Also restore them when a stored result is read, using the service list already stored in that analysis's `context`.
   - Rewrite the prompt's tone rules: direct, plain spoken Turkish, no hedging or disclaimer phrases.
   - Keep "no automatic remediation" and "evidence IDs only".
   - Record `prompt_version: "root-cause-prompt.v2"` inside the result JSON.
2. **Incident list.**
   - Opens on the "Açık" tab.
   - Incidents that started in the last 24 hours are listed first.
   - Older ones sit in a collapsed "Daha eski olaylar (N)" group in the same list.
3. **Live detection notice.**
   - While a local fault experiment is active or recovering, the dashboard layout polls every 10 s for the experiment's first anomaly and incident, on any page.
   - The first time they appear, it shows one dismissible notice: "Sentinel orders-api'deki sapmayı 2 dakikada yakaladı", with a link to the incident (or to Deneyler if no incident has opened yet).
   - The notice is shown once per experiment and polling stops when no experiment is running.
4. **Spread diagram in the incident detail.**
   - The incident's services are drawn as boxes, with arrows only where the existing dependency map (`overview.dependencies`) links them.
   - The root service is orange. The others are ordered left to right by their first linked decision time.
   - It has a text alternative and is shown only for incidents with two or more services.
5. **Accessibility pass on dashboard screens, both themes.**
   - Text contrast at least 4.5:1, large text and UI parts at least 3:1.
   - A visible focus ring on every interactive element.
   - Incident rows, tabs, the tour, the notice and the diagram are reachable and usable by keyboard.
   - Login is excluded.
6. **"Dün bu saatte" on service charts.**
   - The service detail charts get a toggle that draws the same window 24 hours earlier as a dashed grey line under today's line.
   - It uses the existing series endpoint with a shifted range.
   - Missing buckets stay gaps and are never drawn as zero.

7. **Plain end-user text (added 2026-12-09 at the user's request, frontend only).**
   - The incident record shows "Sentinel" and a plain method hint instead of `isolation_forest` and the `if-…` model version.
   - Record IDs (`decision:<uuid>`), trace IDs and raw event codes (`http.server`) are not shown.
   - Unknown metric and link keys render as nothing, never as raw snake_case. `first_anomaly` and the oldest-job metric get labels.
   - Dashboard and landing copy avoid developer words: "yerel/local", percentile ranges, "pencere", `5xx`; the landing animation names the mascot Sentinel.

**Out:**
- Any new endpoint, model field or migration.
- Incident auto-resolve and noise reduction (spec `incident-noise-reduction`).
- Push or e-mail notifications.
- Model accuracy figures in the UI (shown in the terminal at the presentation).
- The login screen, and the landing "Erişim isteyin" CTA and contact form.

**Existing behaviour preserved:**
- Context sent to the provider stays redacted and bounded. Aliases are restored only after the response, on our side.
- Analysis remains advisory and on request.
- Evidence IDs are validated as before.
- The 24-hour maximum range of the series endpoint is unchanged.
- The list API and incident status flow are unchanged.

## Acceptance criteria

**Backend analysis**
- [ ] `Service_4`, `SERVICE_4` and `service_4` in provider output are all restored to the real service name. Unknown indexes are left unchanged. → `auto:test`
- [ ] A stored result that still contains an alias is served with the real name, and the stored row is not modified. → `auto:test`
- [ ] The prompt contains no "state uncertainty" / "definitive diagnosis" wording. It keeps the no-automatic-remediation rule. New results carry `prompt_version`. → `auto:test`
- [ ] The backend suite passes. → `auto:test`

**Incident list**
- [ ] The incident page opens on "Açık". Incidents older than 24 h are grouped under a closed "Daha eski olaylar" group. A selected old incident opens its group. → `auto:test` + `manual:ui`

**Live detection notice**
- [ ] With an active experiment, the first anomaly/incident shows the notice once, on any dashboard page. Polling stops when no experiment is active. → `auto:test` + `manual:ui`

**Spread diagram**
- [ ] A two-or-more-service incident shows the diagram with the root in orange and arrows only for known dependencies. It has a text alternative. → `auto:test` + `manual:ui`

**Accessibility**
- [ ] A scripted contrast and focus audit of ana-sayfa, genel-durum, servisler, olaylar and deneyler, in both themes, reports no failures. → `manual:ui`

**Yesterday comparison**
- [ ] The "Dün bu saatte" toggle draws the shifted series as dashed. Missing buckets show as gaps. → `auto:test` + `manual:ui`

**Plain end-user text**
- [x] No rendered template interpolates record IDs, model versions, detector names or raw event codes, and copy carries no developer words; the guard test fails on the previous code. The incident record in the browser shows no UUID, hex ID or algorithm name. → `auto:test` + `manual:ui`

**Checks**
- [ ] `npx vitest run` and `npm run build` pass. → `auto:test`, `auto:check`

## Affected areas

| Area | Planned change |
|---|---|
| `backend/demo/incident_analysis.py` | Case-insensitive alias restore (service and deployment), prompt tone rules, `prompt_version` in result |
| `backend/demo/serializers.py` (analysis output) | Read-time alias restore from stored `context` |
| `backend/demo/tests/` | Alias, read-time restore and prompt tests |
| `frontend/src/components/dashboard/IncidentWorkspace.vue` | Default tab, recent/older grouping, diagram slot |
| `frontend/src/components/dashboard/SpreadDiagram.vue` (new) | Spread diagram |
| `frontend/src/components/dashboard/DetectionNotice.vue` (new), `src/views/DashboardLayout.vue`, `src/stores/experiments.ts` | Live notice and bounded polling |
| `frontend/src/views/ServiceDetailView.vue`, `HoverChart.vue` | Yesterday toggle and dashed series |
| `frontend/src/styles/*.css`, dashboard components | Contrast and focus fixes from the audit |
| `EvidenceTable.vue`, `IncidentWorkspace.vue`, `analysis/state.ts`, `shared/plain-ui.test.ts` | Plain end-user text; unused detector label removed; guard test |

## Open questions

Resolved 2026-12-05 by Yasin Serhat Peker, who accepted the recommendations:

1. If a deviation is caught before an incident opens, the notice says "Sentinel orders-api'de sapma gördü". When the incident opens, the link switches to the incident without a second notice.
2. Stored suggestions get their aliases restored at read time. Their tone changes only when someone presses "Yeniden incele".
3. Small shared colour-token adjustments are allowed when the accessibility audit requires them.
