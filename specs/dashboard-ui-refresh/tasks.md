---
slug: dashboard-ui-refresh
title: An enterprise-grade refresh of the signed-in dashboard in the landing page's visual language
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-12-11 19:35
updated: 2026-12-11 20:20
---

# Tasks — An enterprise-grade refresh of the signed-in dashboard in the landing page's visual language

## Phase 0 — Probe and gates

- [x] Read applicable rules and the landing spec.
- [x] Record all blocking decisions in `design.md`.
- [x] Live browser audit of every screen (dark at 1440 and 375 px; light from product captures);
  findings in design.md → Probe findings.
- [ ] Record verification baselines (`npx vitest run`, `npx vue-tsc --noEmit`).
- [x] Resolve open questions 1–6 with the requester (2026-12-11).
- [x] Decide open question 7: time range on Genel durum added (2026-12-11).

## Phase 1 — Implement

### Step 1 — Foundations and shell

- [ ] Type, radius, spacing and shadow tokens in `tokens.css`; tints moved from `public.css`.
- [ ] Button set and `StatusPill.vue`.
- [ ] `PageHeader.vue`; visible `h1` from route meta; page lines in i18n.
- [ ] Grouped side menu with the light active style; segmented tabs restyled.
- [ ] Page header row with bell and avatar menu; separate top bar removed; project menu in the side menu; sign-out in the avatar menu.
- [ ] `dashboardHome` → Genel durum; Ana sayfa renamed "Başlarken" in the menu.
- [ ] Sixteen-pixel line icons for the menu (inline SVG).
- [ ] Motion reduced as in design.md → Motion.

### Step 2 — Genel durum and Servisler

- [ ] Overview summary strip, key figures row, light rhythm chart, services table.
- [ ] Overview time range (1 sa / 6 sa / 24 sa) sharing the range-to-bucket map with Servisler.
- [ ] Service sub-header, service select, two-column panels, chips, recent incidents table.

### Step 3 — Olaylar and Bildirimler

- [ ] Incident list rows with pills; detail header with actions; light finding card.
- [ ] Notification inbox list and header actions.

### Step 4 — Remaining screens

- [ ] Ayarlar setting rows and channel "⋯" menu.
- [ ] Kurulum stepper, code blocks, tables.
- [ ] Deneyler radio list and timeline.
- [ ] Ekip and Geçmiş tables.
- [ ] Ana sayfa / FirstSteps checklist (per open question 3).
- [ ] Copy pass: first person removed, page lines, empty states.

### Tests

- [ ] Scale test (AC1), no-navy test (AC2), page-title test (AC3), copy test (AC4), overview range test (AC9).
- [ ] Update view tests that select by removed classes.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| AC1 | `auto:test` | pass 2026-12-11: `tests/views/dashboard-scale.test.ts` |
| AC2 | `auto:test` | pass 2026-12-11: `tests/views/dashboard-scale.test.ts` |
| AC3 | `auto:test` | pass 2026-12-11: `tests/views/dashboard-scale.test.ts` |
| AC4 | `auto:test` | pass 2026-12-11: `tests/views/dashboard-scale.test.ts` |
| AC5 | `auto:check` | pass 2026-12-11: vitest 47 files / 192 tests, vue-tsc clean |
| AC6 | `manual:ui` | pass 2026-12-12: all 10 screens at 375 / 1024 / 1440 px, light TR and dark EN, scripted check for horizontal overflow and text contrast found none (logo excepted); figure dividers fixed. Screenshots were reviewed in the browser, not attached |
| AC7 | `manual:ui` | pass 2026-12-12: one focus outline on every control; account, project and row menus open with ↓ and move with ↑/↓/Home/End, Escape returns focus; range and incident tabs, incident rows and the confirm dialog reachable; text and pills meet AA in both themes |
| AC8 | `manual:ui` | pass 2026-12-12: with "Hareketi azalt" no animation or transition runs on five screens (Web Animations API count 0); the system setting uses the same CSS rule (not emulated in the pane) |
| AC9 | `auto:test` | pass 2026-12-11: `tests/views/dashboard-scale.test.ts` |
| AC10 | `auto:test` + `manual:ui` | pass 2026-12-12: `dashboard-scale.test.ts`; browser at 688 and 375 px: no auto-jump, row opens a full-height panel, focus inside, close button and Escape return to the list and focus the row |
| AC11 | `auto:test` + `manual:ui` | auto pass 2026-12-12: `tests/incidents/list-tools.test.ts`; browser: severity filter 12 → 7 rows, bulk bar counts only incidents each change applies to; bulk resolve run on demo data 2026-12-12: 2 selected (1 investigating, 1 resolved) → button and dialog said 1, one toast "1 olay kapatıldı.", tabs İncelemede 1 → 0. Bulk "İncelemeye al" not run: no open incident in the demo data |
| AC12 | `manual:ui` | pass 2026-12-12: two unread rows selected, POST inbox/read → 200; the new "reporting-worker olayı kapandı" row is read and Okunmamış shows 0 (page reloaded mid-check, so the before/after count was read from the network log) |
| AC13 | `manual:ui` | pending |
| AC14 | `auto:test` | pass 2026-12-12: `tests/composables/shortcuts.test.ts`; browser: `?`, `g n`, `g h`, `g i`, `j` |

- [ ] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: dashboard-ui-refresh`.
