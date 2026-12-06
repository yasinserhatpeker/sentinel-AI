---
slug: analysis-language
title: Incident suggestions in the reader's language
author: Yasin Serhat Peker
area: backend
status: active
verification: full
created: 2026-12-06 09:35
updated: 2026-12-06 09:43
branches: feature/analysis-language → main
---

# Incident suggestions in the reader's language

## Problem

The dashboard now runs in Turkish or English, but Sentinel's incident suggestion
(probable cause, next steps, other possible causes) is always written in Turkish. The
prompt in `backend/demo/incident_analysis.py` asks the provider for Turkish, and nothing
records which language a request wanted. In English mode the incident page shows a
Turkish suggestion with the note "Sentinel writes its suggestions in Turkish for now."

## Scope

**In:**

- The analyze request carries the reader's language (`tr` or `en`).
- The language is stored in the analysis `context` JSON and in its `result`.
- The provider prompt asks for natural, plain Turkish or English with the same rules
  (short sentences, no semicolons, no hedging, polite imperatives for next steps, plain
  metric names, no automatic remediation).
- The incident detail returns the latest analysis in the language the page asks for, so
  a suggestion is never shown in a language other than the selected one.
- When an incident already has a suggestion in the other language and none in the
  selected language, the page asks Sentinel for one in the selected language on its own,
  once per incident and language. After that both stay stored and switching is instant.
- The old "Turkish for now" note is removed.

**Out:**

- Translating a stored suggestion after the fact.
- Asking Sentinel on its own for an incident that was never reviewed in any language
  (the user still starts the first review).
- Languages other than Turkish and English.
- Changes to the evidence context, redaction, aliasing, limits or retry rules.
- Local LLM hosting or fine-tuning (out of project scope).

**Existing behaviour preserved:**

- A request without a language is treated as Turkish, so older clients keep working.
- Analyses stored before this change have no language key and are treated as Turkish.
- Provider output stays advisory and is validated exactly as today.
- No model or migration change.

## Acceptance criteria

- [x] `POST /api/incidents/v1/<id>/analyze/` accepts `language` `tr` or `en`, defaults to `tr`, rejects any other value with 400, and stores the language in `context` → `auto:test`
- [x] The provider instructions ask for English when the analysis language is `en` and for Turkish when it is `tr`, and both versions keep the safety and format rules → `auto:test`
- [x] `GET /api/incidents/v1/<id>/?language=…` returns the latest analysis in that language (older analyses count as `tr`) and the list of languages that already have a suggestion → `auto:test`
- [x] `PROMPT_VERSION` changes and `result` records the language, so results stay traceable → `auto:test`
- [x] The incident page sends the current language with every detail read and review request → `auto:test`
- [x] Switching the dashboard language on an incident shows the suggestion in the new language, asking Sentinel once if none exists yet. A suggestion in the other language is never shown → `manual:ui`
- [x] With a configured provider, an English request returns an English suggestion on a demo incident → `manual:ui`
- [x] Backend tests, frontend typecheck, unit tests and build pass → `auto:check`

## Affected areas

| Area | Planned change |
|---|---|
| `backend/demo/serializers.py` | Optional `language` on `IncidentActionSerializer` (detail, status, analyze) |
| `backend/demo/views/incidents.py` | Store the language in `context`, pick the analysis by language, return the language list |
| `backend/demo/incident_analysis.py` | Language-specific instruction block, `PROMPT_VERSION` v4, keep the language in `context` and `result` |
| `frontend/src/analysis/service.ts`, `stores/incidents.ts`, `types.ts` | Send the language, reload on language change, ask once when only the other language exists |
| `frontend/src/components/dashboard/IncidentWorkspace.vue` | Remove the "Turkish for now" note |
| `docs/incidents/correlation.md` | Prompt language note |
| Tests | Backend analyze, detail and prompt tests, frontend request and copy tests |

## Open questions

Resolved 2026-12-06 by the user:

1. The language is kept in the existing `context` JSON, not a new model field. No
   migration (09:38).
2. A suggestion is always shown in the selected language. When only the other language
   exists, the page asks Sentinel for the selected one (09:38).
