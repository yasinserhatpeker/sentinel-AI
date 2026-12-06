---
slug: analysis-language
title: Incident suggestions in the reader's language
author: Yasin Serhat Peker
area: backend
status: active
created: 2026-12-06 09:35
updated: 2026-12-06 09:43
---

# Tasks — Incident suggestions in the reader's language

## Phase 0 — Probe and gates

- [x] Read applicable rules and the incident analysis flow.
- [x] Record blocking decisions in `design.md`.
- [x] Record verification baselines on `main`: backend `manage.py test demo` 247 OK, `npx vitest run` 137 passed (2026-12-06 09:40).
- [x] Resolve open questions 1–2 with the user (2026-12-06 09:38).

## Phase 1 — Implement

- [x] `language` on `IncidentActionSerializer`, analyze view stores it in `context`.
- [x] Instruction core plus Turkish and English blocks, `PROMPT_VERSION` v4, `complete_analysis` keeps the language in `context` and `result`.
- [x] Detail picks the analysis by language and returns `analysis_languages`.
- [x] Frontend sends the language, reloads on change, asks once when only the other language exists, removes the "Turkish for now" note.
- [x] `docs/incidents/correlation.md` line.
- [x] Backend tests: default, `en`, invalid value, prompt blocks, detail selection. Frontend tests: request language, auto-request guard.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Analyze accepts, validates and stores language | `auto:test` | `test_analysis_request_records_the_reader_language`, `test_completed_analysis_keeps_its_language_beside_the_evidence` pass |
| Prompt follows the language | `auto:test` | `test_prompt_asks_for_the_reader_language_and_keeps_the_shared_rules` passes |
| Detail picks by language, old rows `tr` | `auto:test` | `test_detail_shows_only_the_reader_language_and_lists_finished_languages` passes |
| Prompt version changed | `auto:test` | v4 asserted in `test_incidents.py` and `test_deployments.py` |
| Frontend sends the language | `auto:test` | `service.test.ts` "incident service language", `analysis-language.test.ts` pass |
| Always the selected language | `manual:ui` | 2026-12-06 09:43 incident 0d1af1b3 (two Turkish suggestions): switching to English showed no Turkish text, Sentinel reviewed once in English. Switching back showed the Turkish suggestion at once with no new run (3 analyses in total) |
| English suggestion on a demo incident | `manual:ui` | 2026-12-06 09:43 Gemini returned an English cause and three English next steps, stored with `language: en` and `root-cause-prompt.v4` |
| Backend tests, typecheck, tests, build | `auto:check` | 2026-12-06 09:41 backend `manage.py test demo` 251 OK. Frontend `npx vitest run` 141 passed, `npx vue-tsc --noEmit` clean, `npx vite build` passed |

- [x] Record every automatic command result.
- [x] Confirm the commit trailer uses `Spec: analysis-language`.
