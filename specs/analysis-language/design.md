---
slug: analysis-language
title: Incident suggestions in the reader's language
author: Yasin Serhat Peker
area: backend
status: active
created: 2026-12-06 09:35
updated: 2026-12-06 09:43
---

# Design — Incident suggestions in the reader's language

## Approach

**Request.** `backend/demo/serializers.py` gets `ANALYSIS_LANGUAGES = ("tr", "en")` and
`IncidentActionSerializer` gains `language = ChoiceField(ANALYSIS_LANGUAGES, default="tr")`.
Detail (query), status and analyze (body) all validate through it in `scoped_incident`,
so every incident response follows the reader's language. An unknown value fails closed
with 400.

**Storage.** No model change. `IncidentAnalyzeView` creates the analysis with
`context={"language": language}`. `complete_analysis` reads `analysis.context.get("language", "tr")`
and stores the finished context as `{**build_incident_context(...), "language": language}`.
The provider never sees this key, because `_free_provider_context` copies only its own
allowlisted fields. `result` also records `"language"` next to `"prompt_version"`.

**Prompt.** `call_external_llm(context, language)` builds the instructions from a shared,
language-neutral core (role, untrusted context, JSON keys, evidence rules, deployment
rules, limits, availability, aliases unchanged, no automatic remediation) plus one
language block:

- `tr`: today's Turkish block, unchanged in meaning.
- `en`: clear, concise, plain American English for a non-technical operator. Plain metric
  names in prose (for example "database query time" instead of db_query_p95_ms) with
  technical terms explained briefly. Short sentences, no semicolons, no hedging phrases
  or disclaimers. next_steps as direct, polite instructions ("Check…", "Compare…").

`PROMPT_VERSION` becomes `root-cause-prompt.v4`. Evidence context, aliasing, size limits,
schema and validator are unchanged.

**Detail.** `IncidentDetailView` validates the query with `IncidentDetailQuerySerializer`
and passes the language to `_incident_data`:

- `analysis` is the latest analysis whose `context.language` equals the requested
  language. Rows without the key count as `tr`. The match is done in Python over the
  incident's analyses (a handful per incident), so it works the same on PostgreSQL and
  the SQLite test database.
- `analysis_languages` lists the languages that have a complete analysis, so the page
  knows another language exists. Additive fields inside `incidents.v1`.
- The list endpoint's `analysis_status` stays "latest analysis in any language".

**Frontend.**

- `getIncident` and `analyzeIncident` send `language: locale.value`.
- `IncidentDetail` gains `analysis_languages: ("tr" | "en")[]`.
- `stores/incidents.ts`:
  - reloads the selected incident when the locale changes.
  - After a detail read, when `analysis` is null and `analysis_languages` is not empty,
    it calls `requestAnalysis()` once per incident and language (a `Set` guard, so a
    failed run is not repeated on its own).
- The existing pending, retry and failed states then show as usual.
- `IncidentWorkspace.vue`: the `turkishNote` copy and line are removed.

**Docs.** `docs/incidents/correlation.md` gets one line: suggestions are written in the
language of the request, recorded in the analysis context and result.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed: one key in the existing analysis context JSON, no personal data, same retention as the analysis row`
- Migration required: no

### Authentication and query visibility

- Status: `not_applicable: same endpoints, same IsDashboardUser permission and workspace/environment/service scope`

### Mutation, audit and logging

- Status: `confirmed: an automatic request in the selected language is the same analyze call, recorded with requested_by and created_at like a manual one. Nothing new is logged`

### Telemetry contract and privacy

- Status: `confirmed: the redacted, aliased provider context is unchanged. Only the instruction text changes, and it contains no user data`

### Operational safety

- Status: `confirmed: provider output stays advisory and validated. At most one extra external call per incident and language, only after a user already asked for a review. Rollback is a revert`

## Probe findings

- `backend/demo/incident_analysis.py` — one instruction string, Turkish rules hard-coded,
  `PROMPT_VERSION = "root-cause-prompt.v3"`. `complete_analysis` overwrites `context`.
- `backend/demo/views/incidents.py` — `IncidentAnalyzeView` creates the analysis from the
  scope body only. `_incident_data` returns the latest analysis.
- `backend/demo/serializers.py` — `IncidentActionSerializer` (environment, service).
- `backend/config/test_settings.py` — SQLite in memory, migrations off.
- `frontend/src/stores/incidents.ts` — `open`, `poll`, `requestAnalysis`.
- `frontend/src/components/dashboard/IncidentWorkspace.vue` — `turkishNote` in English mode.
- The analysis is only created by the analyze endpoint (no automatic trigger today).

## Rejected alternatives

| Option | Why not |
|---|---|
| New `IncidentAnalysis.language` field | Needs a migration. The user chose the existing JSON |
| Ask the provider for both languages in one call | Doubles output size against the token caps and the 240-character item limit |
| Translate the stored result on display | A second call per view, and a translation can drift from the cited evidence |
| Show the other language with a note | The user wants the suggestion always in the selected language |
| Read the language from `Accept-Language` | The dashboard choice is explicit in the app, the browser header may differ |

## API and data contract

- `POST /api/incidents/v1/<id>/analyze/` body adds optional `language: "tr" | "en"`
  (default `tr`). The response adds `language`.
- `GET /api/incidents/v1/<id>/` query adds optional `language` (default `tr`). The
  incident adds `analysis_languages`. `analysis` adds `language`.
- Compatibility: older clients that send no language get Turkish, as today.

## Impact analysis

- Changed: analyze and detail requests, the stored context and result, prompt text, the
  incident page language handling.
- Possibly affected: backend tests that assert the instruction text or the detail shape.
- Risk: English output quality differs from Turkish. Checked manually on a demo incident.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-06 | Replaces the dashboard-language decision "suggestions stay Turkish with a note" | The user asked for suggestions in the selected language |
| 2026-12-06 | Language kept in `context` JSON, no migration (user, 09:38) | No model change before the presentation |
| 2026-12-06 | Always show the selected language, ask once when only the other exists (user, 09:38) | A suggestion in another language is not useful to the reader |

## Rules consulted

- `CLAUDE.md`
- `specs/README.md`
- `backend/.ai/README.md`, `backend-conventions.md`, `drf-viewsets.md`, `queryset-authorization.md`, `testing.md`
- `frontend/.ai/README.md`
