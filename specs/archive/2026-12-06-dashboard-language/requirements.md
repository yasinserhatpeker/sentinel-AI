---
slug: dashboard-language
title: Natural English across the application and a language choice in the dashboard
author: Yasin Serhat Peker
area: frontend
status: done
verification: full
created: 2026-12-05 21:25
updated: 2026-12-06 09:31
branches: feature/dashboard-language → main
---

# Natural English across the application and a language choice in the dashboard

## Problem

The public pages (landing, contact, signup, login) already offer Turkish and English, but
parts of the English read as translated rather than written: "Track deviations from
nearby times and dependent services in one incident", "Verify suggested checks against
your team's observations", "Service work increases", "allowed fields of request records".
Spelling mixes British and American forms ("organisations"). Signup error messages stay
Turkish when English is selected.

The dashboard is Turkish only. Its text is written directly into about 45 components and
helper modules (roughly 380 strings with Turkish characters, more without), so there is
no way to show it in English. A visitor who reads the site in English lands in a Turkish
dashboard after signing in.

## Scope

**In:**

- Review and rewrite every English string on the public pages in natural, plain American
  English, following the same copy rules as Turkish (no semicolons, no question
  headings except FAQ items, Sentinel by name, no "AI" claims beyond the SentinelAI brand).
- Signup error messages in both languages.
- A language choice (Türkçe / English) in the dashboard top bar, the same "Dil / Language" menu as on the public pages.
- Every dashboard screen, dialog, toast, tour step, empty state, chart label, aria label
  and Sentinel sentence in both languages.
- Dates, times and numbers formatted for the chosen language (`tr-TR` / `en-US`).
- One shared choice: the dashboard and the public pages read and write the same saved
  language, and `<html lang>` follows it.

**Out:**

- Languages other than Turkish and English.
- Translating `docs/`, specs, commit history, backend log messages or API error codes.
- Service names, metric keys, evidence IDs, code snippets on Kurulum and model versions
  (shown as they are in both languages).
- The login screen, the landing "Request access" CTA and the contact form. They stay
  exactly as they are, text included (standing rule).

**Existing behaviour preserved:**

- Turkish stays the default for a first visit with no saved choice.
- Turkish copy is unchanged except where a key has to be split to share a sentence shape.
- The theme choice, toasts, tour and transitions behave as today.

## Acceptance criteria

- [x] Every Turkish message key has an English value and the reverse, checked by type and test → `auto:test`
- [x] No dashboard component or helper keeps user-visible Turkish text outside the message modules → `auto:test`
- [x] English copy follows the copy rules (no semicolons, no question headings outside FAQ, no "AI"/"artificial intelligence"/model names) → `auto:test`
- [x] Choosing English from the dashboard top bar language menu switches every visible screen without a reload and survives a reload → `manual:ui`
- [x] Choosing a language on a public page carries into the dashboard after sign-in, and the reverse → `manual:ui`
- [x] Dates and numbers follow the chosen language on Genel durum, Servisler, Olaylar and Deneyler → `manual:ui`
- [x] Signup error messages appear in the chosen language → `auto:test`
- [x] No screen scrolls sideways in English at 375, 768, 1000 and 1440 px (longer words) → `manual:ui`
- [x] Typecheck, unit tests and build pass → `auto:check`

## Affected areas

| Area | Planned change |
|---|---|
| `frontend/src/i18n/` (new) | Locale store, `t()` helper, number/date formatters, Turkish and English message modules by area |
| `composables/public-preferences.ts` | Locale moves into the shared i18n store, same storage key |
| Dashboard components, views, `analysis/*`, `telemetry/*`, `workspace/*` copy helpers | Strings replaced by message keys |
| `TopBar.vue` | Language menu, reusing the public `LanguageMenu.vue` |
| Public pages | English rewrites, signup errors through the message modules |
| Tests | Key parity, no hard-coded Turkish in dashboard code, English copy rules |

## Open questions

Resolved 2026-12-05 21:40 by the user's approval of the recommendations:

1. Sentinel's incident suggestion stays Turkish in both languages. English mode shows a
   short note that Sentinel writes suggestions in Turkish. Generating it in the reader's
   language is a later change to the LLM contract.
2. The question headings on the landing page become statements in both languages.
3. Two commits: public English and signup errors first, dashboard language second.
