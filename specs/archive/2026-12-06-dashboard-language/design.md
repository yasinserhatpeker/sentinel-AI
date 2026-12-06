---
slug: dashboard-language
title: Natural English across the application and a language choice in the dashboard
author: Yasin Serhat Peker
area: frontend
status: done
created: 2026-12-05 21:25
updated: 2026-12-06 09:31
---

# Design — Natural English across the application and a language choice in the dashboard

## Approach

A small in-house i18n module, no new dependency.

- `src/i18n/locale.ts` owns `locale: Ref<"tr" | "en">`, reads and writes the existing
  `sentinel-public-locale` key, and sets `<html lang>`. `usePublicPreferences()` returns
  the same ref, so public pages keep working unchanged.
- Messages live in `src/i18n/messages/<area>.ts` (common, home, overview, services,
  incidents, experiments, setup, projects, tour, sentinel, public). Each file exports a
  Turkish object and an English object typed as `typeof tr`, so a missing English key
  is a compile error.
- `t(key, params?)` reads the current locale. Plurals and sentences with values are
  small functions in the message module (`(n: number) => …`), not string templates, so
  Turkish suffixes and English plurals are each written naturally.
- `formatNumber`, `formatDateTime`, `formatTime` and `formatRelative` wrap `Intl` with
  the current locale. Existing `toLocaleString("tr-TR", …)` calls move to them.
- Helpers that build Sentinel sentences (`sentinel-voice.ts`, `sentinel-finding.ts`,
  `home-copy.ts`, `incident-story.ts`, `owl-status.ts`, `greeting.ts`, `clock-suffix.ts`)
  take the message set as input, so their tests can check both languages.
- The top bar shows the public pages' `LanguageMenu.vue` ("Dil / Language" menu) next to the theme button.
- English rewrites follow American spelling and the existing copy rules.

### English copy review (public pages)

| Where | Today | Proposed |
|---|---|---|
| How it works, step 2 | Track deviations from nearby times and dependent services in one incident. | Problems that happen close together, or in services that depend on each other, are grouped into one incident. |
| How it works, step 3 | Review the related measurements and request records. Use Sentinel's suggestion as a starting point. | Review the related measurements and traces. Start from Sentinel's suggestion. |
| Feature item 3 | Verify suggested checks against your team's observations. | Check Sentinel's suggestions against what your team sees. |
| Audience title | For the teams responsible for running services. | For the teams who keep services running. |
| Enterprise tagline | For organisations and larger teams | For organizations and larger teams |
| Enterprise feature | Planning for your team | Rollout planning with your team |
| FAQ, data | …plus the allowed fields of request records. | …and a limited set of trace fields. |
| FAQ, free plan | One project with all of its services monitored, incidents grouped into one flow and Sentinel's investigation suggestions. | One project with all of its services, related problems grouped into incidents, and Sentinel's investigation suggestions. |
| FAQ, enterprise | We will price your plan by project count and plan your team structure and setup needs together. | We'll price your plan by project count and work out the setup with you. |
| Preview scenarios | The team sees an alert and suggested check. | The team sees the alert and what to check first. |
| Preview, CPU | Service work increases. | The service gets busier. |
| Signup errors | Turkish only | English set added |

Every other English string gets the same review during implementation. Rewrites that
change meaning are listed in `tasks.md` for approval.

## Blocking decisions

### Data ownership and retention

- Status: `not_applicable: the language choice is kept only in the browser's local storage, no server data changes`
- Migration required: no

### Authentication and query visibility

- Status: `not_applicable: no new endpoint or query, access rules unchanged`

### Mutation, audit and logging

- Status: `not_applicable: no server-side state change, nothing new is logged`

### Telemetry contract and privacy

- Status: `not_applicable: telemetry schemas, ingestion and LLM prompts are unchanged (open question 1 keeps the suggestion prompt as it is)`

### Operational safety

- Status: `not_applicable: frontend copy only, rollback is a revert`

## Probe findings

- `frontend/src/composables/public-preferences.ts` — locale already stored under
  `sentinel-public-locale`, shared by landing, contact, signup and login.
- `frontend/src/components/public/*.vue` — copy objects per component with `tr`/`en`.
- `frontend/src/workspace/plan.ts` — `signupMessage()` has Turkish text only.
- Dashboard: about 45 files hold Turkish strings directly (largest: `SetupView.vue`,
  `analysis/home-copy.ts`, `analysis/sentinel-finding.ts`, `ExperimentsView.vue`,
  `IncidentWorkspace.vue`, `analysis/experiment-flow.ts`).
- `backend/demo/incident_analysis.py` — the suggestion prompt asks for Turkish. No other
  user-visible backend text, timeline and errors are codes mapped in the frontend.
- `frontend/src/views/sentinel-copy.test.ts` — copy rule checks for Turkish, to be
  extended to English.

## Rejected alternatives

| Option | Why not |
|---|---|
| `vue-i18n` | A new dependency and string-key lookups without type checks. The app needs two languages and typed messages, which a small module covers. |
| Translate on the server | Dashboard copy lives in the frontend, and the API returns codes. |
| Separate English dashboard routes | Duplicates every view and breaks shared links. |

## API and data contract

- Endpoint(s): none.
- Compatibility: the saved language key and its values are unchanged.

## Impact analysis

- Changed: nearly every dashboard file's text, the top bar menu, public English copy.
- Possibly affected: layout with longer English words (checked by the overflow audit),
  string-matching tests that assert Turkish text.
- Risk: a missed string shows Turkish in English mode. The "no hard-coded Turkish" test
  catches strings with Turkish characters, a manual pass catches the rest.
- Recommendation: two commits, public English first, dashboard second.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-06 | Language choice sits in the top bar as the same menu the public pages use, replacing the settings menu entry approved on 2026-12-05 (user request 09:25) | One familiar control in both places, easier to find than inside settings |
| 2026-12-05 | Turkish stays the default (approved 21:40) | Current behaviour and audience |
| 2026-12-05 | American English spelling (approved 21:40) | One consistent form, matches most of today's copy |
| 2026-12-05 | Incident suggestions stay Turkish with a note in English mode | Keeps the LLM contract and stored analyses unchanged before the presentation |
| 2026-12-06 | Copy objects sit next to the code that uses them through `defineCopy({ tr, en })` instead of central `src/i18n/messages/` files, and formatting uses `intlLocale()` with `Intl` directly | Same compile-time key parity with less indirection, each screen's two languages are read side by side |

## Rules consulted

- `CLAUDE.md`
- `specs/README.md`
- `frontend/.ai/README.md`, `frontend-ai-rules.md`, `project-conventions.md`
