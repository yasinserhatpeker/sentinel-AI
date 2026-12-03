---
slug: eight-distinct-faults-and-terminal-scores
title: Eight distinct local faults and terminal detector scores
author: Yasin Serhat Peker
area: ml
status: active
verification: full
created: 2026-12-02 10:56
updated: 2026-12-02 10:56
branches: codex/landing-preview-cleanup
---

# Eight distinct local faults and terminal detector scores

## Problem

The local demo supports four fault behaviours. Developers also need a readable, honest F1 and recall report in the terminal.

## Scope

**In:** Four additional distinct, bounded local fault behaviours; eight-scenario verifier; developer UI choices; read-only terminal score command.

**Out:** Production fault injection, automatic model activation, changing training labels or fitting on fault data.

**Existing behaviour preserved:** Original four types, audited recovery, common-window detector comparison.

## Acceptance criteria

- [x] Eight distinct fault types are valid and backed by real demo-service behaviour → `auto:test`
- [x] The verifier covers each type once and respects recovery windows → `auto:test`
- [x] The terminal command displays actual F1, recall, counts and unavailable results honestly → `auto:test`
- [x] The frontend builds with all eight developer options → `auto:build`

## Affected areas

| Area | Planned change |
|---|---|
| Backend | Fault choices, validation, comparison signal mapping, management commands |
| Demo services | CPU work, real database query load, bounded memory allocation and task failure injection |
| Frontend | Developer-only fault selector and parameter handling |

## Open questions

None.
