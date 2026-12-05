---
slug: operator-incident-access
title: Operator access and cross-service incident view
author: Yasin Serhat Peker
area: platform
status: done
created: 2026-11-28 16:02
updated: 2026-12-05 10:09
---

# Tasks — Operator access and cross-service incident view

## Phase 0 — Probe and gates

- [x] Read applicable rules and reference implementation.
- [x] Record all blocking decisions in `design.md`.
- [x] Record verification baseline: frontend build and 10 tests passed before this change.

## Phase 1 — Implement

- [x] Add explicit operator membership and auth role.
- [x] Restrict dashboard reads and developer/machine writes.
- [x] Add explicit all-service incident scope.
- [x] Update incident UI to default to all services and permit filtering.
- [x] Add access and scope tests plus operator setup documentation.
- [x] Mark stale overview rows unknown and count unresolved incidents without a 24-hour cutoff.
- [x] Keep unresolved incidents in the list across history ranges.
- [x] Put incident summary and next action before technical evidence; collapse raw records.
- [x] Keep detailed telemetry quality in the developer API and remove its operator view.
- [x] Simplify navigation headers and the incident list.
- [x] Move AI recommendation to the primary incident workflow and collapse long timelines.
- [x] Verify the live incident screen and updated build.
- [x] Automatically refresh pending incident analysis without leaving the user on a static loading message.
- [x] Verify new backend and frontend behavior.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|
| Access matrix | `auto:test` | 2026-11-28: `python3 manage.py test demo.tests` with `config.test_settings` — 135 tests passed. |
| Incident scope | `auto:test` | 2026-11-28: included in 135 passing backend tests; explicit all-service, single-service, denial and time bounds covered. |
| Frontend | `auto:build` | 2026-11-28: `npm run build && npm test` — build and 11 tests passed. |
| Diff integrity | `auto:check` | 2026-11-28: `git diff --check` passed. |
| Trustworthy status and open incidents | `auto:test` | 2026-11-28: isolated API image, `python -m django test demo.tests --settings=config.test_settings` — 138 passed after the `overview.v3` contract and developer-only quality access. |
| Operator frontend | `auto:build` | 2026-11-28: `npm run build && npm test` — build and 11 tests passed after removing developer quality panel; final contract build also passed. |
| Incident guidance and navigation | `auto:build` | 2026-11-29: `npm run build && npm test` — build and 11 tests passed; live browser showed the shortened list, prominent Turkish analysis, collapsed evidence and timeline, and removed repeated labels. |
| Analysis language | `auto:test` | 2026-11-29: 17 incident tests passed; two live incident analyses completed with Turkish results after worker deployment. |

- [x] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: operator-incident-access` if a commit is later authorized.

## Closing note — 2026-12-05

Closed during `codebase-cleanup` with open items. The delivered work is merged and later specs built on it. These items were not pursued further.

Open when closed:

- Confirm the commit trailer uses `Spec: operator-incident-access` if a commit is later authorized.
