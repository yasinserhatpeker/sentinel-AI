---
slug: auth-transition-and-skeletons
title: Sign-in and sign-out loading screen, and skeletons for slow views
author: Yasin Serhat Peker
area: frontend
status: active
verification: full
created: 2026-12-04 22:58
updated: 2026-12-04 23:04
branches: feature/auth-loading → main
---

# Sign-in and sign-out loading screen, and skeletons for slow views

## Problem

Signing in and out has no visible transition. After "Giriş yap" the button only dims
until the dashboard appears, and "Çıkış yap" jumps straight to the landing page. A reload
on a dashboard route shows an empty page while the session is restored.

Several slow parts of the dashboard show a short text ("Yükleniyor…", "Ölçümler
yükleniyor…") or nothing at all while their first data arrives. Only Genel durum and the
Olaylar list use the existing `LoadingSkeleton`.

## Scope

**In:**

- **Auth transition screen**, one component for three moments:
  - signing in, from a successful "Giriş yap" until the first dashboard page is shown:
    "Giriş yapılıyor…";
  - signing out, from "Çıkış yap" until the landing page is shown: "Çıkış yapılıyor…";
  - restoring a session on reload of a dashboard route: "Oturum açılıyor…".
  - Full-screen veil in the dashboard look: surface background, the Sentinel owl
    (`OwlMark`, breathing), the SentinelAI word mark and one short line.
  - Light and dark theme; reduced motion stops the animation; `role="status"`.
- **Skeletons for slow first loads** (see open question 3 for the list), built on the
  existing `LoadingSkeleton` styles.
  - A skeleton is shown only while a part has no data yet. Refreshes keep the current
    data on screen, so polling never flickers.

**Out:**

- Any change to `LoginView.vue` (markup, classes or copy) and to the landing CTA and
  contact form.
- Backend, API or auth changes.
- Route-chunk loading between dashboard pages.

**Existing behaviour preserved:** the login form, its error message and redirect,
sign-out clearing the session, polling intervals, and every empty and error state.

## Acceptance criteria

- [x] Frontend type-check, production build and unit tests pass. → `auto:build`
- [x] The auth transition state starts and ends at the agreed points (sign-in success,
      sign-in failure, sign-out, restore), with the minimum display time. → `auto:test`
- [x] A failed sign-in shows no transition screen after the failure and the form error
      appears as today. → `auto:test`
- [ ] Sign-in, sign-out and reload transitions checked in the browser, light and dark,
      at 1440 px and 375 px. → `manual:ui`
- [x] Each listed view shows its skeleton on first load and keeps data during refresh. → `manual:ui`

## Affected areas

| Area | Planned change |
|---|---|
| `frontend/src/stores/session.ts` | Transition state (`signing-in`, `signing-out`, `restoring`, null). |
| `frontend/src/components/AuthTransition.vue` | New full-screen transition screen. |
| `frontend/src/App.vue` | Renders the transition screen above the routes. |
| `frontend/src/router/index.ts` | Ends the transition after navigation settles. |
| `frontend/src/router/access.ts` | A sign-in without a deep link lands on Ana sayfa. |
| `frontend/src/components/LoadingSkeleton.vue` | New variants for the listed views. |
| Listed views and panels | Skeleton in place of the loading text on first load. |
| `frontend/src/styles.css` | Transition-screen and skeleton rules. |

## Open questions

Resolved 2026-12-04 by the author: all four proposals approved as written.

1. **Login screen.** The standing rule is "Login ekranına dokunma". Proposal: leave
   `LoginView.vue` untouched. The transition screen is drawn by `App.vue` on top of it
   after a successful sign-in, driven from the session store, which `LoginView` already
   calls. Is covering the login page this way acceptable?
2. **Timing.**
   - The screen appears after a 150 ms delay, so a very fast step does not flash.
     Amended 2026-12-04: sign-in and sign-out show at once; only the restore keeps the
     delay (see the design decision log).
   - Once shown, it stays at least 600 ms. Amended 2026-12-04: 2 s for sign-in and
     sign-out (design decision log).
   - On a failed sign-in it never stays up: the form and its error return at once.
3. **Skeleton targets** (first load only):
   - Servisler: the four chart panels (today "Yükleniyor…" in each header);
   - Deneyler: the experiment flow and history before the first list arrives;
   - Olaylar: the incident detail while an incident opens;
   - Olay sayfası: the metric panel ("Ölçümler yükleniyor…"), the related-records search
     ("İlgili servis kayıtları aranıyor…") and Sentinel's suggestion while it is being
     prepared ("Sentinel düşünüyor…" stays as the text, with skeleton lines under it);
   - Genel durum: the rhythm band ("Ritim ölçülüyor…");
   - Veri sağlığı panel ("Veri sağlığı yükleniyor…"). Dropped: the panel is not
     mounted on any page (design decision log).
   Genel durum service cards and the Olaylar list already have skeletons; Ana sayfa is
   static.
4. **Branch.** Work is on `feature/auth-loading` from `main`, separate from
   `fix/natural-copy`. Commit subject `feat: …` with `Spec: auth-transition-and-skeletons`.
