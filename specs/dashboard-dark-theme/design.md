---
slug: dashboard-dark-theme
title: Dark theme toggle for the dashboard
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-12-04 23:12
updated: 2026-12-04 23:17
---

# Design — Dashboard dark theme

## Approach

- **Tokens first.**
  - The dashboard already reads most colours from CSS variables (`--color-surface`,
    `--color-card`, `--color-line`, `--color-ink`, …), and `.dark` already defines dark
    values for the public pages.
  - Hard-coded colours in the dashboard rules and components become variables, with new
    ones where needed. Examples: `--color-chart-line`, `--color-chart-band`,
    `--color-skeleton`, `--color-scene` for the dark Sentinel scenes.
  - Each variable gets a light value equal to today's colour and a dark value under `.dark`.
- **Theme state.** `usePublicPreferences().theme` becomes the single source (open
  question 2). `DashboardLayout` toggles `dark` on `<html>` while mounted (open question
  3) and keeps `meta[name=theme-color]` in step.
- **Button.** Reuse the landing `ThemeToggle` icons inside a top-bar round button, so both
  places look related but fit their bars.
- **Dark palette.**
  - Page `#0b1422`, cards `#172538`, lines `#2d3a4c`. These are the landing page's dark
    values.
  - The Sentinel scenes get a slightly lifted navy, so they still read as distinct
    panels.
  - Values are checked for AA with a contrast script before use.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed` (open question 2 approved). Reuse the existing browser-local
  `sentinel-public-theme` flag; no server data, no personal data.
- Migration required: no.

### Authentication and query visibility

- Status: `not_applicable: no API call, route guard or auth change`

### Mutation, audit and logging

- Status: `not_applicable: no state-changing server path`

### Telemetry contract and privacy

- Status: `not_applicable: no telemetry, API or external egress change`

### Operational safety

- Status: `confirmed` — rollback is reverting the commit.

## Probe findings

- `styles.css` defines light tokens in `:root` and dark ones in `.dark`; the landing and
  contact pages put `.dark` on their wrapper `div`.
- `ThemeToggle.vue` is a landing-styled button (square, Tailwind tokens).
- Hard-coded colours: about 28 in the dashboard part of `styles.css` and about 70 in
  dashboard components (most in `IncidentWorkspace`, `ExperimentsView`, `UndoToast`,
  `RhythmBand`).
- The auth transition already has a dark variant; its colour choice moves to the shared
  theme.

## Rejected alternatives

| Option | Why not |
|---|---|
| CSS `filter: invert()` for dark mode | Breaks charts, the owl and brand colours. |
| Dark mode only through `prefers-color-scheme` | The author asked for a toggle. |

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-04 | Spec opened as draft | Author request: a dark background toggle in the dashboard like the landing page. |
| 2026-12-04 | Spec approved with all four proposals | Author approval. |
| 2026-12-04 | Dashboard roles live in a plain `:root` block, not `@theme`; `color-scheme: dark` is set only on `html.dark`, so the public contact form keeps its native controls | Theme variables that no utility class uses may be dropped; the wrapper-scoped public `.dark` must not change form controls. |
| 2026-12-04 | The dark Sentinel scenes use `--color-scene` (#1a2f4d) with a hairline edge instead of the public `--color-band` | Distinct from the dark page without changing the landing band. |

## Rules consulted

- `AGENTS.md` / `CLAUDE.md`, `specs/README.md`, `frontend/.ai/`
- `specs/dashboard-sentinel-design/`, `specs/dashboard-top-bar/`, `specs/public-landing-page/`
