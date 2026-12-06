---
slug: ui-ux-audit
title: Fix the navigation, interaction and consistency issues found in the dashboard audit
author: Yasin Serhat Peker
area: frontend
status: active
verification: full
created: 2026-12-06 19:46
updated: 2026-12-06 20:02
branches: fix/ui-ux-audit → core-development
---

# Fix the navigation, interaction and consistency issues found in the dashboard audit

## Problem

An audit of the whole dashboard on 2026-12-06 (every page, dark and light theme, Turkish
and English, desktop and a 375 px phone, the top bar menus, dialogs and the tour) found
issues in four groups. The IDs below are used in `design.md` and `tasks.md`.

**Navigation and routing**

- **R1.** A sign-in link to Setup loses its target. `/login?next=/kurulum` lands on
  Home, because `/kurulum` is missing from the allowed return paths in `router/access.ts`.
- **R2.** The SentinelAI logo goes to Overview (`/genel-durum`), while Home
  (`/ana-sayfa`) is where sign-in lands and the first menu item.
- **R3.** An unknown service (`/servisler/does-not-exist`) still shows the full service
  page: empty charts, "Veri gelmiyor" and Sentinel saying "Son bir saatte hiç sapma
  görmedim". Only the line "adında izlenen bir servis yok" tells the truth.
- **R4.** An unknown incident (`/olaylar/<id>`) shows three messages at once ("Bu
  sekmede olay yok", "Ayrıntıyı görmek için listeden bir olay seçin", "Bu olay
  bulunamadı"). The error stays after clicking Olaylar in the menu, because
  `clearSelection` does not clear it. After that click no incident is selected, while
  opening the page fresh selects the first one.
- **R5.** The incident list always opens on the "Açık" tab. When it is empty (today: 0
  open, 11 resolved) the page shows "Bu sekmede olay yok" above a selected, resolved
  incident that is not in the visible list.

**Interaction**

- **I1.** Top bar menus do not close each other. With the account menu open, opening the
  language menu leaves both open and the account menu covers "English".
- **I2.** Some controls have no hover state: every segmented control (incident status
  tabs, time range, severity, duration), the "Karar kaydı" and "Gelişmiş" toggles, and
  the logo link.
- **I3.** Hover styles also apply on touch screens, so a tapped menu item can stay
  highlighted on a phone. Only the motion rule in `base.css` is limited to
  `(hover: hover)`.

**Layout**

- **V1.** The Setup code snippet wraps inside words (`product` / `ion`,
  `SENTINE` / `L_INGEST_KEY`) and moves `export` onto its own line.
- **V2.** On Overview the four status figures sit in a three-column grid, so "Açık olay"
  is alone on a second row.
- **V3.** On a phone the top bar takes two rows and the project button shows only
  "Projeler", without the current project.
- **V4.** The project menu list is cut through an item with no sign that it scrolls.

**Copy and consistency**

- **C1.** The service page contradicts itself. The header says "Normal" and Sentinel
  says "Şu an sakin. Son bir saatte hiç sapma görmedim", while the response time card
  says "Normalin üstünde, 19:42'den beri".
- **C2.** Numbers are not formatted for the language. Turkish percentages appear as both
  `%5` (service page) and `0%` (incident evidence), and decimals use a point.
- **C3.** The incident evidence shows "İşlemci: şimdi 1%, normalde 1%, değişim 1,5 kat". The ratio uses
  unrounded values while the values are shown rounded.
- **C4.** Fault types on Deneyler are always English ("High latency", "Error burst"),
  also in Turkish.
- **C5.** The language button says only "Dil" / "Language" and not which language is on.
- **C6.** The same Setup page is called "Kurulum ve plan" in the account menu and
  "Kurulum ve anahtarlar" in the project menu.

## Scope

**In:** every finding above, with unit tests where the behaviour is logic.

**Out:**

- The login screen, the landing page "Erişim isteyin" CTA and the contact form.
- The public pages were not audited visually, because that needs signing out. A
  separate pass can follow if wanted (open question 4).
- Backend, API and data model changes. No migration.
- New features or a redesign.

**Existing behaviour preserved:**

- Old links (`/app`, `/panel`, `/rehber`, `/anomaliler?…`) keep redirecting as today.
- Sign-in still accepts only same-origin dashboard paths as `next`.
- Copy rules: the owl is Sentinel, no "AI" / "yapay zeka" / "Isolation Forest" in UI
  copy, no question headings, no semicolons.
- Keyboard focus rings, the tour, toasts and reduced motion keep working.

## Acceptance criteria

- [ ] `/login?next=/kurulum` returns to Setup after sign-in. Unsafe `next` values are still dropped (R1) → `auto:test`
- [ ] The logo goes to the agreed page (R2) → `manual:ui`
- [ ] An unknown service shows one clear "not found" state with a way back to the service list, without charts or a Sentinel verdict (R3) → `manual:ui`
- [ ] An unknown incident shows one message. Opening Olaylar from the menu afterwards clears it and selects an incident (R4) → `auto:test` + `manual:ui`
- [ ] The incident list opens on a tab that contains the selected incident, and on "Tümü" when "Açık" is empty (R5) → `auto:test`
- [ ] Opening any top bar menu closes the others (I1) → `manual:ui`
- [ ] Every clickable control listed in I2 has a visible hover state, and hover styles apply only to pointers that can hover (I2, I3) → `manual:ui`
- [ ] The Setup snippet keeps every line whole and scrolls sideways when needed. Copy still copies the same text (V1) → `manual:ui`
- [ ] Overview figures fit one row on desktop and a balanced grid on a phone (V2) → `manual:ui`
- [ ] The phone top bar shows the current project and does not break into an untidy second row (V3, V4) → `manual:ui`
- [ ] The service page header, Sentinel line and cards agree (C1) → `auto:test` + `manual:ui`
- [ ] Percentages and decimals follow the selected language everywhere in the dashboard (C2) → `auto:test`
- [ ] The evidence ratio is not shown when the shown values are equal, or the values gain precision (C3) → `auto:test`
- [ ] Fault type names, the language button and the Setup menu entries follow the decisions on open questions 2, 3 and C6 → `manual:ui`
- [ ] `npm test`, `vue-tsc` and the build pass → `auto:check`

## Affected areas

| Area | Planned change |
|---|---|
| `frontend/src/router/access.ts` | Add `/kurulum` to the return paths |
| `frontend/src/views/DashboardLayout.vue` | Logo target |
| `frontend/src/views/ServiceDetailView.vue` | Not-found state, consistent status line |
| `frontend/src/views/IncidentsView.vue`, `stores/incidents.ts`, `components/dashboard/IncidentWorkspace.vue` | Error reset, selection on menu click, starting tab |
| `frontend/src/components/dashboard/TopBar.vue`, `ProjectMenu.vue`, `components/public/LanguageMenu.vue` | Menus close each other, language shown, project name on phones |
| `frontend/src/components/dashboard/SegmentedTabs.vue`, `styles/*.css` | Hover states, `(hover: hover)` guard |
| `frontend/src/views/SetupView.vue` | Snippet without in-word wrapping |
| `frontend/src/views/OverviewView.vue` or its panel | Figure grid |
| `frontend/src/analysis/state.ts`, `sentinel-finding.ts`, `labels.ts` | Locale-aware numbers, ratio rule, fault names |

## Open questions

1. ~~Where the logo goes.~~ Resolved 2026-12-06 19:55: Home, as recommended. Recommendation was: Home (`/ana-sayfa`), the same place sign-in
   lands. The alternative is keeping Overview.
2. ~~Fault type names in Turkish.~~ Resolved 2026-12-06 19:55: Turkish names, as recommended. Recommendation was: Turkish names in Turkish mode
   ("Yüksek gecikme", "Hata patlaması", "Yavaş veritabanı", "Kuyruk birikmesi", "İşlemci
   yükü", "Veritabanı sorgu yükü", "Bellek baskısı", "Görev hatası"). The alternative is
   keeping the English names as technical terms.
3. ~~Language button.~~ Resolved 2026-12-06 19:55: show TR / EN, as recommended. Recommendation was: show the active language as "TR" / "EN" next to
   the globe. `LanguageMenu.vue` is shared with the landing navbar, so the landing
   button changes the same way. The CTA and contact form are not touched. The
   alternative is a dashboard-only change.
4. ~~Public pages.~~ Resolved 2026-12-06 19:55: left out of this spec, as recommended. I did not audit landing, sign-up and contact visually, because I do
   not sign you out. Recommendation: leave them out of this spec. If you want them
   checked, you can sign out in the browser pane and I will audit them in a follow-up.
