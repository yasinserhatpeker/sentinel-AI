---
slug: dashboard-home-and-tour
title: Dashboard home page and first-visit tour
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-12-04 21:50
updated: 2026-12-04 21:52
---

# Design — Dashboard home page and first-visit tour

## Approach

**Visual language.** Same as `dashboard-sentinel-design`:

- Sentinel panel on light drift shapes, with the owl breathing and blinking.
- Serif only for Sentinel's sentences.
- Hidden page `h1`; short noun section headings ("Akış", "Ekranlar", "Terimler",
  "Bilinmesi gerekenler").
- Staggered rise and card hover lift. Under reduced motion everything is static.

**Ana sayfa (`views/HomeView.vue`).**

- Static copy kept in one module (`analysis/home-copy.ts`) so the copy test can read it.
- The Akış steps are drawn as a horizontal line of four numbered nodes. On narrow screens
  they become a vertical list.
- Screen cards are `RouterLink`s, each with a small glyph and two lines: what the screen
  shows and when to open it.
- The glossary is a `<dl>`. The safety notes are a quiet list with no warning colours.
- No live counters. Live state belongs to Genel durum, which avoids duplicating the
  overview.

**Tour (`components/dashboard/SentinelTour.vue` + `analysis/tour.ts`).**

- `tour.ts` holds the pure logic:
  - `TOUR_STEPS`: id, target nav key, title, text, optional page link.
  - `nextStep`, `previousStep`: clamped, with the last "İleri" finishing the tour.
  - `shouldAutoStart(storage)`.
  - `markSeen(storage)`.
  - Storage is injected so tests use an in-memory map. Read errors (private mode) count
    as "seen", so the tour never loops.
- The component renders through `Teleport` to `body`:
  - A full-screen dim layer with an SVG mask cut-out around the target nav item, whose
    position is measured by `getBoundingClientRect` and updated on resize and scroll.
  - A speech card next to the cut-out, with a tail pointing at the item: the owl, a step
    counter ("2 / 6"), the title, one or two sentences and the controls.
  - The card is a `role="dialog"` with `aria-modal="true"`, labelled by its title and
    described by its text. On open, focus moves to the primary button; Tab cycles inside
    the card; on close, focus returns to the previously focused element.
  - Below 820 px there is no cut-out; the card is centred.
- `DashboardLayout` marks nav links with `data-tour="<nav key>"`. It starts the tour when
  `shouldAutoStart` is true after the session restores. Ana sayfa starts it through a
  small `useTour()` store shared by the layout and the home view.
- **Landing (approved 2026-12-04):** the guard keeps `/genel-durum` as the default. On the
  first visit, before the flag is set, the layout replaces the route with `/ana-sayfa`
  only when the user arrived at the default destination (not a deep link).

**Tour steps (copy in Sentinel's voice).**

1. Ana sayfa: "Ben Sentinel. Servislerinizin ritmini izler, normalden ayrılan dakikayı
   size gösteririm. Bu sayfada ne yaptığımı ve ekranları özetledim."
2. Genel durum: "Sistemin şu anki halini tek cümleyle burada söylerim. Ritim şeridindeki
   turuncu atım, fark ettiğim dakikadır."
3. Servisler: "Bir servisin yanıt süresi, hataları ve trafiği burada; gölgeli alan o
   servisin normal aralığı."
4. Olaylar: "İlişkili sapmaları tek olayda toplarım. İsterseniz ne yapılabileceğini
   öneririm; öneri kesin değildir, son karar sizindir."
5. Deneyler: "Yerel ortamda bilerek bir arıza başlatıp benim ne kadar sürede fark
   ettiğimi görebilirsiniz. Deney süresi dolunca servis eski haline döner."
6. Ana sayfa (closing): "Öğreticiyi istediğiniz zaman Ana sayfadan yeniden başlatabilirsiniz."

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Scope, source and retention/deletion behaviour: one browser-local boolean flag under the
  already approved `sentinel-dashboard-intro-seen` key. No server data, no personal data.
- Migration required: no.

### Authentication and query visibility

- Status: `confirmed`
- Access mode and scope: `/ana-sayfa` uses the existing `requiresAuth` dashboard layout.
  The page makes no API call.
- Denial behaviour: unchanged (401 redirects to `/login?next=`).

### Mutation, audit and logging

- Status: `not_applicable: no state-changing path; the tour flag is local UI state only`

### Telemetry contract and privacy

- Status: `not_applicable: no telemetry, API or external egress change`

### Operational safety

- Status: `confirmed`
- Retry/idempotency, fault-injection controls and rollback: the tour cannot block the
  dashboard. Skip and Escape always close it, and a storage failure counts as seen.
  Rollback is reverting the commit.

## Probe findings

- `frontend/src/views/GuideView.vue` wraps `components/HomeDashboard.vue`, which uses
  question headings ("Sistem nasıl çalışır?") and duplicates the overview counters.
- `frontend/src/router/access.ts:1` — `dashboardHome = "/genel-durum"` is used by the guard
  and the login redirect.
- `frontend/src/views/DashboardLayout.vue` — the account menu has the only link to
  `/rehber`.
- `specs/dashboard-redesign/design.md` — `sentinel-dashboard-intro-seen` is already the
  approved `localStorage` key for the first-visit introduction.

## Rejected alternatives

| Option | Why not |
|---|---|
| Third-party tour library (Shepherd, Driver.js) | A new dependency for six steps; it does not match the canvas style. |
| Server-side "tour seen" per user | Needs a model change and migration for a UI nicety. |
| Username in the `localStorage` key | Writes an identifier to browser storage; per-browser memory is enough. |
| Multi-page tour that highlights elements inside each screen | Breaks on empty or loading pages and is much longer. Links per step cover the need. |
| Keeping `/rehber` beside Ana sayfa | Two guides drift apart. |

## API and data contract

- No endpoint changes.

## Impact analysis

- Changed: router, layout, one new view, one new component, pure tour module, removal of
  the old guide.
- Possibly affected: `router/access.test.ts` (nav meta), any bookmark to `/rehber`
  (redirect kept).
- Risk: the overlay could cover the page if positioning fails. Mitigated by always
  rendering the card and by Escape/skip; no cut-out on narrow screens.
- Recommendation: implement after the `dashboard-sentinel-design` work is committed.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-04 | Ana sayfa above Genel durum, with app info, usage and a first-visit tour | Author request. |
| 2026-12-04 | Spec approved with all four proposals | Author approval. |
| 2026-12-04 | `/ana-sayfa` added to the safe post-login destinations | Found while splitting commits: `next=/ana-sayfa` fell back to Genel durum. |
| 2026-12-04 | Sentinel panel sentence starts with the local-time greeting and username (see `dashboard-top-bar`) | Author request. |

## Rules consulted

- `AGENTS.md` / `CLAUDE.md`
- `specs/README.md`
- `frontend/.ai/`
- `specs/dashboard-redesign/`, `specs/dashboard-sentinel-design/`
