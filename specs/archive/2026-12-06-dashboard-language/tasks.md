---
slug: dashboard-language
title: Natural English across the application and a language choice in the dashboard
author: Yasin Serhat Peker
area: frontend
status: done
created: 2026-12-05 21:25
updated: 2026-12-06 09:31
---

# Tasks — Natural English across the application and a language choice in the dashboard

## Phase 0 — Probe and gates

- [x] Read applicable rules and reference implementation.
- [x] Record all blocking decisions in `design.md`.
- [x] Record verification baselines: `npx vitest run` on `main` → 129 passed (2026-12-05 21:24).
- [x] Resolve open questions 1–3 with the user (2026-12-05 21:40).

## Phase 1 — Implement

Commit 1, public English:

- [x] Review every English string on landing, preview and signup, apply the agreed rewrites. Contact and login stay as they are (standing rule).
- [x] Signup error messages in both languages.
- [x] Question headings on the landing page become statements in both languages.
- [x] English copy rule test.

Commit 2, dashboard language:

- [x] `src/i18n/` locale store and `defineCopy()` typed for parity, `intlLocale()` for formatting (see design decision log).
- [x] `usePublicPreferences()` uses the shared locale.
- [x] Language menu in the top bar, the same component as the public pages (moved out of the settings menu 2026-12-06).
- [x] Move dashboard text to message modules, area by area: layout and top bar, home and tour, overview, services, incidents, experiments, setup and projects, toasts and dialogs.
- [x] Sentinel sentence helpers take the message set, tests cover both languages.
- [x] English mode notes that Sentinel writes incident suggestions in Turkish.
- [x] Replace direct `toLocaleString("tr-TR")` calls with `intlLocale()`.
- [x] Key parity test and "no hard-coded Turkish in dashboard code" test.
- [x] Overflow audit in English at 375, 768, 1000 and 1440 px.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Key parity | `auto:test` | `defineCopy({ tr, en: NoInfer<T> })` fails typecheck on a missing key, `i18n.test.ts` passes |
| No hard-coded Turkish | `auto:test` | `i18n.test.ts` scan passes |
| English copy rules | `auto:test` | `sentinel-copy.test.ts` public English and `i18n.test.ts` helper checks pass |
| Signup errors localized | `auto:test` | `plan.test.ts` English signup cases pass |
| Typecheck, tests, build | `auto:check` | 2026-12-06 00:19 `npx vitest run` 137 passed, `npx vue-tsc --noEmit` clean, `npx vite build` passed |
| Switch without reload, survives reload | `manual:ui` | 2026-12-06 09:30 top bar language menu switch tr → en → tr in place, choice kept across navigation and reload, `<html lang>` follows. Typecheck, 137 tests and build pass, no sideways scroll at 375/768/1000/1440 px |
| Shared choice public ↔ dashboard | `manual:ui` | 2026-12-06 landing and signup read the same saved choice and switch with it |
| Locale formats | `manual:ui` | 2026-12-06 English shows "December 5 at 09:45 AM", Turkish keeps `tr-TR` formats |
| No sideways scroll in English | `manual:ui` | 2026-12-06 Ana sayfa, Genel durum, Servisler, Olaylar, Deneyler, Kurulum at 375/768/1000/1440 px: overflow 0, no Turkish text in English mode |

- [x] Record every automatic command result.
- [x] Confirm the commit trailer uses `Spec: dashboard-language`.
