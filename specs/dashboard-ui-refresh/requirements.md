---
slug: dashboard-ui-refresh
title: An enterprise-grade refresh of the signed-in dashboard in the landing page's visual language
author: Yasin Serhat Peker
area: frontend
status: active
verification: full
created: 2026-12-11 19:35
updated: 2026-12-11 20:20
branches: feature/dashboard-ui-refresh
---

# An enterprise-grade refresh of the signed-in dashboard in the landing page's visual language

## Problem

The landing page now reads as a calm, light product page: Geist, one accent word per
heading, four soft tints, 6 px buttons and no labels above headings (spec
`landing-enterprise-redesign`). The signed-in dashboard still uses the older
"Sentinel scene" style from spec `dashboard-sentinel-design`, and next to the new landing
it looks like a different, template-made product:

- **Heavy navy blocks.** Six large dark panels in the light theme (overview rhythm band,
  incident finding, home flow, first steps, setup intro, experiment flow), plus a navy
  active menu item and navy segmented tabs. Three or four of them can be on screen at once.
- **No visible page title.** Every screen's `h1` is screen-reader only. Each page opens
  with a card or a sentence, so the reader cannot tell where they are at a glance.
- **Repeated equal card grids.** Overview services, home "Ekranlar" and setup blocks are
  grids of equal cards whose text repeats ("Normal", "Sakin, her zamanki ritminde").
- **No consistent scale.** The dashboard uses 15 different corner radii (2–999 px),
  14 font sizes (11–29 px), buttons of 36, 38, 40 and 46 px height, and three
  different focus styles.
- **Decorative motion.** Every block rises in with a staggered delay; arrows nudge, the
  settings icon rotates, list rows slide on hover. It reads as a demo, not a work tool.
- **Top bar crowding.** Seven controls with mixed shapes (round icons, a rounded
  sign-out pill with its label, a dashed "Yeni proje" button).
- **Voice.** First-person sentences ("… sapma gördüm") and "Sentinel:" prefixes read as
  a chatbot rather than a monitoring product.
- **Flat navigation.** Up to ten menu items in one list with no grouping between
  watching (overview, services, incidents) and configuring (setup, team, history, settings).

## Reference research (2026-12-11)

The requester asked for the dashboard to carry the landing page's enterprise look and to
take ideas from the products of Honeycomb and Passbolt. Only public documentation and
release notes were read; no text, image, icon or colour is copied.

| Pattern | Seen in | Use here |
|---|---|---|
| Left menu ordered by task, environment/project switch at the top of it | Honeycomb | Project menu moves to the top of the side menu |
| Home shows a few key charts for a chosen time window and links into detail | Honeycomb | Genel durum: figures strip, one chart, services table |
| History of what people did, one place | Honeycomb | Değişiklik geçmişi as a plain table |
| Filters on top of the list instead of in the sidebar | Passbolt 5 | Status tabs and filters sit on top of each list |
| A details panel beside the selected row | Passbolt 5 | Olaylar keeps list + detail; Ekip and Geçmiş open details beside the row |
| Compact account menu at the top right, next to the avatar | Passbolt 5 | Bell and account only; sign-out, theme, language inside |
| Settings home with short cards that lead to each settings area | Passbolt 5 | Ayarlar opens with section links, then setting rows |

## Scope

**In:**

- **Foundations** in `styles/tokens.css` and `styles/dashboard.css`: a type scale,
  radius scale, spacing scale, one button set, one status-pill component and the four
  landing tints made available to the dashboard as status and grouping colours.
- **Shell:** grouped side menu with the project menu on top and a light active state; the top bar is replaced by a visible
  page header (title, one plain line, actions) on every screen.
- **Screens:** Ana sayfa, Genel durum, Servisler, Olaylar, Bildirimler, Ayarlar, Kurulum,
  Deneyler, Ekip, Geçmiş, and the first-data state (`FirstSteps`). Per-screen changes are
  in design.md → Screen by screen.
- **Navy panels become light** in the light theme; the dark theme keeps its near-black
  surfaces and uses the same layout.
- **Motion** reduced to one short page fade and state changes; staggered rises and hover
  nudges removed.
- **Copy:** page lines and empty states rewritten plainly; first person removed (see open
  question 2). No method, engine, detector or model names (standing rule).
- **Time range on Genel durum** (1 sa, 6 sa, 24 sa; default 1 sa) with the same control
  and buckets as Servisler (1 m, 5 m, 15 m). It drives the rhythm chart, the service
  sparklines, the deviation-time figure and the incident list behind the summary. Status
  pills and open-incident counts stay "now". Existing endpoints only; no API change.
- **Default screen** after sign-in changes from Ana sayfa to Genel durum
  (`dashboardHome` in `router/access.ts`); every route path stays the same.
- **Menu icons**: about ten 16 px line icons drawn for the product, inline SVG.
- **Tests** that hold the scale: radius and font-size values in dashboard files come from
  the tokens, no navy scene in light theme, banned words absent from dashboard copy.

**Out:** new endpoints, stores or routes; changes to what any screen shows or computes,
except the Genel durum time range above; chart library change; a component library dependency; icons from a third-party
set; public pages, sign-in and sign-up (done in
`landing-enterprise-redesign`); mobile apps.

**Existing behaviour preserved:** every route, query, polling interval, permission check,
role-based visibility (team, history, experiments), keyboard path, `aria-*` attribute,
reduced-motion switch, dark theme, TR/EN copy, tour anchors (`data-tour`) and existing
tests' behavioural assertions.

### Scope addition (2026-12-12, user request after the Passbolt review)

Frontend only, existing APIs:

- Olaylar: on screens narrower than the two-column layout the incident detail opens as a side
  panel over the list instead of below it; the list keeps its place. Opening Olaylar on a narrow
  screen no longer jumps into the newest incident.
- Olaylar: a filter bar (service, severity) above the list, and row checkboxes with a bulk bar
  ("İncelemeye al", "Çözüldü olarak işaretle") for people who may change status.
- Bildirimler: row checkboxes with "Okundu işaretle" for the selected rows.
- Empty and first-use states: every list or chart that can be empty says what that means and
  offers one next step.
- Keyboard: `g` then a letter jumps to a page, `j`/`k` move in the incident list, `?` opens a
  shortcut list; shortcuts never fire while typing.

Saved views, incident owner and a profile page need API changes and live in a separate spec.

## Acceptance criteria

- [x] AC1 — Dashboard views and `components/dashboard/` use only radius values from the
  radius tokens and font sizes from the type tokens → `auto:test`
- [x] AC2 — No dashboard component sets `--color-scene` or a navy background in the light
  theme; the active menu item and segmented tabs use the light active style → `auto:test`
- [x] AC3 — Every dashboard route renders a visible `h1` page title from the route meta,
  and the sr-only duplicate is gone → `auto:test`
- [x] AC4 — Dashboard copy (TR and EN) contains no first-person verbs from the list in
  design.md → Copy rules, no banned landing words and no method, engine, detector or model
  name → `auto:test`
- [x] AC5 — `npx vitest run` and `npx vue-tsc --noEmit` pass → `auto:check`
- [x] AC9 — Genel durum time range: changing 1 sa / 6 sa / 24 sa reloads the chart and
  sparklines with the 1 m / 5 m / 15 m bucket, keeps the choice while the page refreshes
  every 30 s, and leaves status pills on the current state → `auto:test`
- [x] AC6 — Every screen checked at 1440, 1024 and 375 px, light and dark, TR and EN;
  before/after screenshots attached in tasks.md → `manual:ui`
- [x] AC7 — Keyboard: menu, project and avatar menus, tabs, incident list and dialogs reachable with
  one visible focus style; text and status pills meet WCAG AA contrast in both themes
  → `manual:ui`
- [x] AC8 — With "Hareketi azalt" on and with the system setting, no animation runs
  → `manual:ui`
- [x] AC10 — Olaylar below the two-column width: detail opens as a side panel with a close
  button and Escape, focus moves into it and back to the row; no auto-jump on a narrow screen
  → `auto:test` + `manual:ui`
- [x] AC11 — Olaylar filter bar narrows the list by service and severity; bulk status change
  applies to every selected incident, resolve asks once, failures are reported → `auto:test` + `manual:ui`
- [x] AC12 — Bildirimler: selected rows can be marked read together → `manual:ui`
- [ ] AC13 — Empty states on Genel durum, Servisler, Olaylar, Bildirimler and Değişiklik geçmişi
  name the reason and one next step → `manual:ui`
- [x] AC14 — Shortcuts: `g o/s/i/n/e/k/a/h`, `j`/`k`, `?`; none fire in inputs or dialogs
  → `auto:test`

## Affected areas

| Area | Planned change |
|---|---|
| `frontend/src/styles/tokens.css`, `dashboard.css`, `app.css` | Scales, buttons, pills, tints, page header, shell |
| `frontend/src/views/DashboardLayout.vue` | Grouped menu, page header slot, visible `h1` |
| `frontend/src/components/dashboard/*` | Restyle; `PageHeader.vue` and `StatusPill.vue` added |
| `frontend/src/views/*View.vue` (dashboard routes) | Per-screen layout and copy |
| `frontend/src/i18n/`, `onboarding/home-copy.ts`, `incidents/sentinel-voice.ts`, `telemetry/owl-status.ts` | Copy only |
| `frontend/tests/views/` | New scale, page-title and copy tests; updated selectors |

## Open questions

Resolved 2026-12-11 with the requester:

1. The overview rhythm chart becomes a light card (blue line, amber deviations); no navy
   panel remains in the light theme.
2. Neutral voice: no first person, no "Sentinel:" prefix; "Sentinel" stays only as the
   name of the suggestion box ("Sentinel önerisi").
3. After sign-in the dashboard opens on Genel durum. Ana sayfa becomes a short
   "Başlarken" page and stays in the menu.
4. The side menu gets our own 16 px line icons as inline SVG; no icon library.
5. Delivery is one PR with four commits in the order of design.md → Approach.
6. "Çıkış yap" moves into the account menu.

7. Genel durum gets the same time range as Servisler (1 sa, 6 sa, 24 sa), default 1 sa.
   Resolved 2026-12-11 ("Evet, ekleyelim").
