---
slug: dashboard-home-and-tour
title: Dashboard home page and first-visit tour
author: Yasin Serhat Peker
area: frontend
status: active
verification: full
created: 2026-12-04 21:50
updated: 2026-12-04 22:03
branches: feature/dashboard-sentinel-design → main
---

# Dashboard home page and first-visit tour

## Problem

A new user who signs in lands on "Genel durum" with no explanation of the product. They
do not know:

- what SentinelAI watches;
- what Sentinel (the owl) does;
- what each screen is for;
- that suggestions are advisory.

The only guide is `/rehber`, reached from a small account-menu link. It is the old
`HomeDashboard` in the previous visual style, with question headings and duplicated
service counters.

`dashboard-redesign` Phase 3 lists a "dismissible first-visit introduction replacing the
`/rehber` guide" that was never built.

## Scope

**In:**

- **Ana sayfa (`/ana-sayfa`).** A new first sidebar item, above "Genel durum", in the
  Sentinel canvas style. Sections:
  - **Sentinel panel:** what SentinelAI does, in two or three plain sentences in
    Sentinel's voice. It has a "Öğreticiyi başlat" button and a "Genel duruma git" link.
  - **Akış:** four steps from measurement to suggestion:
    1. Ölçümler toplanır.
    2. Sentinel normalden ayrılan dakikayı bulur.
    3. İlişkili sinyaller tek olayda birleşir.
    4. İsterseniz Sentinel ne yapılabileceğini önerir.
  - **Ekranlar:** one card each for Genel durum, Servisler, Olaylar and Deneyler. Each
    card says what the screen is for and when to use it, and links to that screen.
  - **Terimler:** a short glossary: Sapma, Normal aralık, p95, Olay, Öneri, Veri gelmiyor,
    Deney.
  - **Bilinmesi gerekenler:**
    - A suggestion is advisory and never acts by itself.
    - Only a redacted incident summary is sent to the provider.
    - Experiments run only locally and end on their own.
- **First-visit tour.** It starts automatically the first time the dashboard opens in a
  browser.
  - Six steps, each a Sentinel speech card that highlights one sidebar item: Ana sayfa,
    Genel durum, Servisler, Olaylar, Deneyler, and a closing step that says where to
    replay it.
  - Controls: İleri, Geri, Öğreticiyi geç. It can be replayed from Ana sayfa at any time.
  - Keyboard: arrows move between steps, Escape skips. Focus stays in the card and
    returns to where it was when the tour ends.
  - The highlight follows the item on resize. Below 820 px the cards are centred and
    nothing is highlighted.
  - Reduced motion removes all tour animation.
- `/rehber` redirects to `/ana-sayfa`. `GuideView.vue`, `HomeDashboard.vue` and their
  unused CSS are removed. The account-menu guide link points to Ana sayfa.

**Out:**

- Self sign-up or any account flow. Access stays by request; "first registration" means
  the first dashboard visit after the first sign-in.
- Server-side "tour seen" state or any model, migration or API change.
- Login screen; landing "Erişim isteyin" CTA and contact form.
- Video, external help links or third-party tour libraries.
- English translation.

**Existing behaviour preserved:**

- `/genel-durum` stays the default destination after sign-in (see open question 1).
- All dashboard routes, scopes and contracts from `dashboard-redesign` and
  `dashboard-sentinel-design`.
- The only `localStorage` key is `sentinel-dashboard-intro-seen`, already approved in
  `dashboard-redesign`. No telemetry, token or personal data is stored.

## Acceptance criteria

- [x] Frontend type-check, production build and unit tests pass. → `auto:build`
- [x] Sidebar order is Ana sayfa, Genel durum, Servisler, Olaylar, Deneyler; `/ana-sayfa`
      is an authenticated route and `/rehber` redirects to it. → `auto:test`
- [x] The tour starts once on a browser without the flag. Finishing or skipping sets the
      flag, and it does not start again. "Öğreticiyi başlat" replays it without clearing the
      flag. → `auto:test`
- [x] Tour step logic: İleri, Geri, Escape and the last step behave as specified, and the
      step list matches the sidebar items. → `auto:test`
- [x] Ana sayfa and tour copy contain no "AI", "yapay zeka" or "Isolation Forest", and no
      question-form headings. → `auto:test`
- [x] Tour card is a labelled modal dialog. Focus is trapped while it is open and returns
      to the previously focused element when it closes. → `manual:ui`
- [x] With reduced motion, the tour and Ana sayfa run no animation. → `manual:ui`
- [x] Signed-in visual check of Ana sayfa and every tour step at 1440 px and 375 px.
      → `manual:ui`

## Affected areas

| Area | Planned change |
|---|---|
| `frontend/src/views/HomeView.vue` | New Ana sayfa. |
| `frontend/src/views/DashboardLayout.vue` | First nav item; tour mount and auto-start; guide link to Ana sayfa. |
| `frontend/src/components/dashboard/SentinelTour.vue` | Tour overlay, spotlight and speech card. |
| `frontend/src/analysis/tour.ts` | Pure step list, navigation and seen-flag logic, with tests. |
| `frontend/src/router/index.ts` | `/ana-sayfa` route; `/rehber` redirect; `nav` meta gains `home`. |
| `frontend/src/views/GuideView.vue`, `components/HomeDashboard.vue`, `styles.css` | Removed or pruned of `home-*` guide rules. |
| `specs/dashboard-redesign/tasks.md` | Phase 3 intro task marked as moved here. |

## Open questions

Resolved 2026-12-04 by the author (all proposals approved as written):

1. The first visit in a browser lands on Ana sayfa with the tour; later sign-ins land on
   Genel durum.
2. The tour is remembered per browser with `sentinel-dashboard-intro-seen`.
3. The tour highlights sidebar items in place; each step has a "Sayfayı aç" link.
4. Work continues on `feature/dashboard-sentinel-design`. The two specs get separate
   commits, and each commit is proposed for approval first.
