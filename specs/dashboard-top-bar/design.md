---
slug: dashboard-top-bar
title: Dashboard top bar with greeting, account and settings
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-12-04 21:56
updated: 2026-12-04 22:01
---

# Design — Dashboard top bar

## Approach

- `analysis/greeting.ts`: `greetingFor(date: Date): "Günaydın" | "Tünaydın" | "İyi akşamlar"`
  using `date.getHours()`; tested at each boundary.
- `TopBar.vue`: a `header` with the greeting on the left (the serif `dash-say` voice is
  not used; plain heading weight, corporate tone) and two 40 px round icon buttons on the
  right. Each button toggles a dropdown anchored below it, `aria-expanded` and
  `aria-controls` set. Escape and outside pointer close it; focus returns to the button.
- `DashboardLayout.vue`: renders `TopBar` at the top of `.dash-main`, above
  `.dash-content`. The sidebar keeps the brand, the menu toggle and the navigation only.
- Same visual language: card surface, thin line border, hover lift, reduced-motion safe.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed` (open question 3 approved). One
  browser-local boolean under `sentinel-dashboard-reduced-motion`; no server data.
- Migration required: no.

### Authentication and query visibility

- Status: `confirmed` — inside the existing `requiresAuth` layout; no API call. The
  username comes from the existing session store.

### Mutation, audit and logging

- Status: `not_applicable: no state-changing server path`

### Telemetry contract and privacy

- Status: `not_applicable: no telemetry, API or external egress change`

### Operational safety

- Status: `confirmed` — rollback is reverting the commit.

## Probe findings

- `frontend/src/views/DashboardLayout.vue` — the account trigger and menu live at the
  bottom of the sidebar (`.dash-account`); there is no top bar.
- `frontend/src/stores/session.ts` — exposes `username` and `role`.
- No settings route or settings data exist in the frontend or backend.

## Rejected alternatives

| Option | Why not |
|---|---|
| Server time or user time zone setting for the greeting | Browser local time is enough for a greeting. |
| Keeping both sidebar and top-bar account controls | Two controls for the same thing. |
| Icon library dependency | Two icons; inline SVG is enough. |

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-04 | Top bar with greeting, user and settings icons | Author request. |
| 2026-12-04 | Spec approved with all four proposals; sidebar user block removed | Author approval. |
| 2026-12-04 | After the author's visual review: greeting moves to the right beside the icons in one Inter style (no grey/bold split); the user icon is a person silhouette, not initials; a "Çıkış yap" button sits at the right end of the bar and leaves the account menu | Author feedback on the first build. |
| 2026-12-04 | The greeting leaves the top bar and opens Sentinel's sentence on Ana sayfa ("İyi akşamlar, <kullanıcı adı>. Ben Sentinel. …"); the top bar keeps only the settings, user and sign-out controls | Author request. |
| 2026-12-04 | Top bar and sidebar brand share one centre line: both 40 px tall with a 28 px top inset | Author request. |
| 2026-12-04 | The motion toggle sets `dash-still` on `<html>`, so teleported tour and dialogs follow it too | One switch for every dashboard surface. |

## Rules consulted

- `AGENTS.md` / `CLAUDE.md`, `specs/README.md`, `frontend/.ai/`
- `specs/dashboard-sentinel-design/`, `specs/dashboard-home-and-tour/`
