---
slug: dashboard-dark-theme
title: Dark theme toggle for the dashboard
author: Yasin Serhat Peker
area: frontend
status: active
verification: full
created: 2026-12-04 23:12
updated: 2026-12-04 23:17
branches: feature/dashboard-dark-theme → main
---

# Dark theme toggle for the dashboard

## Problem

The landing and contact pages have a light/dark toggle. The dashboard is light only. Its
page background, cards, top bar and sidebar always use the light colours.

## Scope

**In:**

- A theme button in the dashboard top bar, styled like the other 40 px round top-bar
  icons. It shows a moon in light mode and a sun in dark mode. Its accessible name is
  "Koyu temaya geç" or "Açık temaya geç", the same as on the landing page.
- A dark version of every dashboard surface:
  - the page background, sidebar, top bar and its menus;
  - cards and panels, tabs, buttons and the Ana sayfa;
  - the Genel durum, Servisler, Olaylar and Deneyler pages;
  - the charts (lines, normal band, flagged minutes, axes, hover box);
  - the tour, the confirm dialog, the undo toast, skeletons and the auth transition
    screen.
- The Sentinel scenes that are already dark (the rhythm band and the experiment flow)
  stay dark and remain distinct from the dark page background.
- Text and controls meet WCAG AA contrast in both themes. The orange anomaly colour
  stays reserved for deviations.

**Out:**

- The login page stays light, as it is today.
- The landing CTA and contact form are unchanged.
- A server-side user preference.

**Existing behaviour preserved:**

- the light theme looks as it does today;
- the reduced-motion switch;
- the tour targets, routes and all copy.

## Acceptance criteria

- [x] Frontend type-check, production build and unit tests pass. → `auto:build`
- [x] The theme choice is read, toggled and stored as agreed (open question 2). → `auto:test`
- [ ] Every dashboard page, the tour, dialogs, toast and skeletons checked in dark and
      light, at 1440 px and 375 px, with no unreadable text or light-only patches. → `manual:ui`
- [x] Contrast of body text, muted text, links and buttons is AA in the dark theme. → `manual:ui`

## Affected areas

| Area | Planned change |
|---|---|
| `frontend/src/components/dashboard/TopBar.vue` | Theme button. |
| `frontend/src/composables/public-preferences.ts` | One shared theme state, if open question 2 is approved. |
| `frontend/src/views/DashboardLayout.vue` | Applies the theme to the dashboard. |
| `frontend/src/styles.css` | Dark values for dashboard colours; hard-coded colours become tokens. |
| Dashboard components and views | Hard-coded colours replaced by tokens (about 70 places). |

## Open questions

Resolved 2026-12-04 by the author: all four proposals approved as written.

1. **Placement.** The button sits in the top bar, left of the settings icon. Alternative:
   a "Koyu tema" switch inside the settings menu, next to "Hareketi azalt".
2. **One shared choice.** The dashboard uses the landing page's saved theme
   (`sentinel-public-theme` in `localStorage`, a UI flag only). Choosing dark in one
   place makes both dark. A first visit follows the operating system, as the landing page
   does today. Alternative: a separate dashboard key.
3. **Teleported surfaces.** While the dashboard is open, the theme class is set on
   `<html>`, so the tour, dialogs and auth screen follow it. It is removed when leaving
   the dashboard, so the login page stays light.
4. **Branch.** Work is on `feature/dashboard-dark-theme` from `main` (includes PRs #30 and
   #31). Commit subject `feat: …` with `Spec: dashboard-dark-theme`.
