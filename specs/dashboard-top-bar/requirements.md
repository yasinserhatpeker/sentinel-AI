---
slug: dashboard-top-bar
title: Dashboard top bar with greeting, account and settings
author: Yasin Serhat Peker
area: frontend
status: active
verification: full
created: 2026-12-04 21:56
updated: 2026-12-04 22:03
branches: feature/dashboard-sentinel-design → main
---

# Dashboard top bar with greeting, account and settings

## Problem

The dashboard has only a sidebar. The account control sits at the bottom of the sidebar,
and nothing greets the signed-in user. The author wants a more corporate frame: a top bar
with a time-of-day greeting, a user icon and a settings icon.

## Scope

**In:**

- **Top bar** above the page content in `DashboardLayout`, on every dashboard route.
  - **Right:** a settings icon button, a user icon button (person silhouette) and a
    "Çıkış yap" button at the end (icon only below 560 px).
- **Greeting on Ana sayfa:** "Günaydın", "Tünaydın" or "İyi akşamlar" with the username,
  chosen from the browser's local time (see open question 1), opens Sentinel's intro
  sentence, e.g. "İyi akşamlar, yasinpeker. Ben Sentinel. …". The top bar shows no text.
- The top bar is vertically aligned with the sidebar brand row.
- **User icon** opens the account menu: username, role and "Nasıl kullanılır?". The account block at the bottom of the sidebar moves here (see open
  question 2).
- **Settings icon** opens a settings menu (see open question 3).
- Icons are inline SVG with accessible names ("Ayarlar", "Hesap menüsü"); menus close on
  outside click and Escape; keyboard reachable.
- At 375 px the icons and the sign-out icon stay visible in one row.

**Out:**

- Server-side user preferences, profile editing or password change.
- Notifications or search in the top bar.
- Login screen; landing "Erişim isteyin" CTA and contact form.

**Existing behaviour preserved:** all routes, the sidebar navigation order, the tour
targets (`data-tour` on sidebar items) and session handling.

## Acceptance criteria

- [x] Frontend type-check, production build and unit tests pass. → `auto:build`
- [x] Greeting function returns Günaydın / Tünaydın / İyi akşamlar at the agreed
      boundaries, and Ana sayfa shows it with the username before Sentinel's sentence. → `auto:test`
- [x] User and settings menus open, close on outside click and Escape, and are keyboard
      reachable with accessible names. → `manual:ui`
- [x] Signed-in visual check at 1440 px and 375 px. → `manual:ui`

## Affected areas

| Area | Planned change |
|---|---|
| `frontend/src/views/DashboardLayout.vue` | Top bar; account menu moves from the sidebar. |
| `frontend/src/components/dashboard/TopBar.vue` | New: greeting, settings and user menus. |
| `frontend/src/analysis/greeting.ts` | New pure greeting function with tests. |
| `frontend/src/styles.css` | Top-bar rules; sidebar account rules removed if unused. |

## Open questions

Resolved 2026-12-04 by the author (all proposals approved as written). The author also
asked that the sidebar user block ("<username> / Geliştirici") be removed, which decision 2
covers.

1. Greeting boundaries by local time: Günaydın 05:00–11:59, Tünaydın 12:00–17:59,
   İyi akşamlar 18:00–04:59. The greeting refreshes each minute while the page is open.
2. The sidebar account block moves into the top-bar user menu, so there is one account
   control.
3. There is no settings page today. Proposal: the settings icon opens a small menu with
   items that already work in the browser, with no new route:
   - "Öğreticiyi başlat";
   - "Hareketi azalt" toggle, stored under a new `localStorage` key
     `sentinel-dashboard-reduced-motion` (a UI flag only; no personal data).
   Alternative: a separate `/ayarlar` page, which needs its own route and content.
4. Work continues on `feature/dashboard-sentinel-design` as a third commit with
   `Spec: dashboard-top-bar`, proposed for approval first.
