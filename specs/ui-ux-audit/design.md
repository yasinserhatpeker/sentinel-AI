---
slug: ui-ux-audit
title: Fix the navigation, interaction and consistency issues found in the dashboard audit
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-12-06 19:46
updated: 2026-12-06 20:02
---

# Design — Fix the navigation, interaction and consistency issues found in the dashboard audit

## Approach

### Navigation and routing

- **R1.** Add `/kurulum` to `dashboardPrefixes` in `router/access.ts`. Extend
  `access.test.ts` with `/kurulum` and keep the unsafe cases.
- **R2.** The logo uses `dashboardHome` instead of a fixed path (after open question 1).
- **R3.** `ServiceDetailView` checks the name against the known service list once the
  list has loaded. An unknown name renders only an empty state ("does-not-exist adında
  izlenen bir servis yok") with links to the services. No charts, no Sentinel line, no
  incident list.
- **R4.** `clearSelection` also clears `error`. When the route loses its `id` and the
  list has incidents, the view selects the first one, the same as on first load. Only
  one message is shown for an unknown incident: the error, without the empty-tab and
  "choose one" lines.
- **R5.** A small pure function picks the starting tab: "Açık" while it has incidents and
  holds the selected one, otherwise "Tümü", which always holds it. The user's
  own tab choice is kept while they stay on the page.

### Interaction

- **I1.** One shared "open menu" state in the top bar: opening the project, language,
  settings or account menu closes the others. `LanguageMenu` gets an optional `open`
  binding so the landing page keeps working on its own state.
- **I2.** Hover states with the existing tokens: segmented buttons change text colour on
  hover when not selected, `summary` toggles get the link hover colour, the logo gets a
  light opacity change.
- **I3.** Dashboard and shared hover rules move inside `@media (hover: hover)`. Focus
  styles stay unconditional.

### Layout

- **V1.** The snippet `pre` uses `white-space: pre`, `overflow-x: auto` and keeps the
  right padding for the Copy button. The copied text is unchanged.
- **V2.** The figures grid uses `repeat(auto-fit, minmax(…))` so four figures share one
  row on desktop and two rows of two on a phone.
- **V3.** On narrow screens the project button shows the current project name (truncated
  with an ellipsis) and the action buttons stay on one row with the project button.
- **V4.** The project list gets a soft bottom fade when it can scroll.

### Copy and consistency

- **C1.** When a card is above its normal range, the Sentinel line names it instead of
  "Şu an sakin", and says it was not counted as a deviation when no minute was flagged.
- **C2.** One `formatPercent` and `formatNumber` helper using `Intl.NumberFormat` with
  `intlLocale()` replaces the hand-built strings in `analysis/state.ts`,
  `sentinel-finding.ts` and the service page.
- **C3.** The ratio is shown only when the rounded values differ. Otherwise the change
  column shows "aynı" / "same", like memory already does.
- **C4.** Fault names move into `defineCopy` with Turkish and English (after open
  question 2).
- **C5.** The language button shows "TR" / "EN" (after open question 3).
- **C6.** Both menus say "Kurulum ve anahtarlar" / "Setup and keys".

## Blocking decisions

### Data ownership and retention

- Status: `not_applicable: UI only. No data is stored or changed. Migration required: no`

### Authentication and query visibility

- Status: `confirmed: no change to permissions. R1 widens the allowed next paths by one dashboard path that already requires sign-in`

### Mutation, audit and logging

- Status: `not_applicable: no state-changing path is added or changed`

### Telemetry contract and privacy

- Status: `not_applicable: no contract change and nothing leaves the browser`

### Operational safety

- Status: `confirmed: frontend only. Rollback is a revert of the branch`

## Probe findings

- `frontend/src/router/access.ts` — `dashboardPrefixes` has no `/kurulum`. Checked in
  the browser: `/login?next=/kurulum` → `/ana-sayfa`.
- `frontend/src/views/DashboardLayout.vue:78` — logo `to="/genel-durum"`.
- `frontend/src/views/IncidentsView.vue` — the `incidentId` watch only clears the
  selection when the id goes away. `stores/incidents.ts` `clearSelection` keeps `error`.
- `frontend/src/components/dashboard/IncidentWorkspace.vue:36` — `tab` starts as `"open"`.
- `frontend/src/components/dashboard/SegmentedTabs.vue` — no `:hover` rule.
- `frontend/src/styles/base.css:14` — the only `(hover: hover)` guard.
- `frontend/src/views/SetupView.vue:408` — snippet `pre` uses `pre-wrap` and
  `overflow-wrap: anywhere`.
- `frontend/src/analysis/state.ts:73-112`, `views/ServiceDetailView.vue:38,57` — percent
  strings built by hand, two different Turkish orders.
- `frontend/src/analysis/labels.ts:65` — fault names in English only.
- Browser checks with no issue: every dashboard route and old redirect resolves, no
  console errors or warnings on any page, no horizontal overflow on desktop or phone,
  English mode has no leftover Turkish text, the tour, dialogs (Escape closes them) and
  focus rings work.

## Rejected alternatives

| Option | Why not |
|---|---|
| Redirect unknown services to the first service | Hides a broken link. A clear empty state tells the user what happened |
| Remember the incident tab in local storage | Old state would hide new open incidents. The starting tab follows the data instead |
| Rewrite the top bar menus as one component | Bigger than needed. A shared open state fixes the overlap |

## API and data contract

- None.

## Impact analysis

- Changed: router access list, dashboard layout, service, incident, setup and overview
  views, top bar menus, shared styles, number formatting.
- Possibly affected: the landing navbar language button (open question 3).
- Risk: hover and number format changes touch many screens. The existing unit tests,
  the copy test and a browser pass over every page cover them.
- Recommendation: one PR, split into one commit per group (routing, interaction,
  layout, copy).

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-06 | Spec approved with the four recommendations: logo to Home, Turkish fault names, TR / EN on the language button, public pages left out (user, 19:55) | Approval |
| 2026-12-06 | Audit covers every dashboard page, both themes, both languages, desktop and phone (user, 2026-12-06) | "genel olarak her şeye bak" |

## Rules consulted

- `CLAUDE.md`
- `specs/README.md`
- `frontend/.ai/frontend-ai-rules.md`, `project-conventions.md`, `template-dialog-modal.md`, `template-module-router.md`
