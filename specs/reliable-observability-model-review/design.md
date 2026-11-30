---
slug: reliable-observability-model-review
title: Reliable observability and model review
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-11-28 09:47
updated: 2026-11-28 09:47
---

# Design — Reliable observability and model review

## Approach

Build on the existing local-only, bounded manual gap repair. A periodic worker will inspect a short, completed lookback for retained raw minute counts and incomplete aggregates, then materialize absent or partial feature windows only when actual source minutes exist. The shared helper keeps one-minute advisory locking and skips complete feature rows so persisted detector decisions remain traceable. The quality API queries existing event/feature tables and the existing feature quality report; no new storage schema is required. Bounds and service scope prevent unbounded dashboard scans.

Keep the current UTC-day split, 60-minute embargo and preregistered feature variants. Fit/threshold selection uses fit and calibration days only. A later normal day and new fault cases remain untouched until candidate choice is frozen. Same-window comparison reports intersection support and unavailable metrics as null. A promotion gate checks independent support and prospective outcomes, but does not activate automatically.

For newly trained artifacts, store complete-source support in the versioned training diagnostics. The promotion review requires the preregistered 100/20/40 chronological fit/calibration/validation counts and 90/20/40 complete-source counts, two fit dates, four later completed fault experiments covering at least three fault kinds, eight common clean windows, and no more missed fault experiments or false alarms than the active model on the same support. At least one error count must improve. Missing evidence blocks promotion; the review does not use the held-out results to retune a candidate. Existing active artifacts stay active. The super-admin activation endpoint enforces this gate for trained candidates.

Use existing incident membership, technical evidence and deployment references. Join evidence only through the same scoped service/time/trace or correlation IDs and return bounded evidence metadata; free-provider prompts remain redacted. The UI reports support and freshness adjacent to quality metrics and keeps LLM hypotheses visibly advisory.

## Blocking decisions

- Data ownership and retention: **confirmed**. Existing local raw retention and aggregate/feature tables remain authoritative. Gap repair never synthesizes events; no migration.
- Authentication and query visibility: **confirmed**. Quality reads use existing authenticated API permission and explicit local environment/service/range filters; invalid scopes fail closed.
- Mutation, audit and logging: **confirmed**. Replay writes only existing local aggregates and absent/partial features. It reports bounded counts without raw payloads. Promotion remains an explicit existing endpoint.
- Telemetry contract and privacy: **confirmed**. Existing telemetry/features schemas stay unchanged; response is a new bounded `quality.v1` read contract. External LLM prompts keep alias/redaction.
- Operational safety: **confirmed**. Replay is idempotent and bounded; it skips complete historical features and does not rescore old decisions. Model comparison and promotion review are read-only until a separate activation action.

## Open questions

None for the local implementation. Independent generalization remains contingent on enough future complete normal windows and fresh fault experiments.

## 29 November extension — versioned queue correction

The old `features.v2` contract takes `TelemetryAggregate.last_value` for the `queue_*_max` fields, losing a queue spike that drains before a minute ends. Keep v2 immutable and write separate `features.v3` rows whose queue maxima use `TelemetryAggregate.maximum`. Reconstruct v3 temporal/dependency context from v3 peers and history. Permit explicit inactive v3 training and same-window candidate-v3 versus active-v2 comparison. The active scoring path remains on v2. Backfill v3 only from retained local aggregate rows, chronologically and without rewriting historical v2 decisions. A queue experiment counts as confirmed evidence only when a complete v3 feature row and the underlying minute aggregates show a real rise.

Promotion clean controls are complete common windows after both compared models existed and outside any recorded fault/recovery window plus 60 minutes of rolling history. Count their active and candidate alerts separately from labelled fault confusion counts. These local controls are an operational normal assumption, not externally labelled ground truth; the gate still requires distinct prospective fault experiments and a strict improvement.

## Rules consulted

- `AGENTS.md`, `specs/README.md`
- `backend/.ai/backend-conventions.md`, `backend/.ai/testing.md`, `backend/.ai/queryset-authorization.md`
- `frontend/.ai/frontend-ai-rules.md`, `frontend/.ai/project-conventions.md`
