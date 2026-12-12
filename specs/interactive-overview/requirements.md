---
slug: interactive-overview
title: An overview that narrows as you select and compares a chosen range with normal
author: Yasin Serhat Peker
area: frontend
status: draft
verification: full
created: 2026-12-12 15:05
updated: 2026-12-12 15:05
branches: core-development
---

# An overview that narrows as you select and compares a chosen range with normal

## Problem

The overview is read, not used. Its four figures and the service chart answer "how does it
look", but the next question ("what was different in these minutes, and where do I go now")
needs the reader to open other pages and compare numbers in their head:

- Clicking a figure or a line does nothing beyond pinning the line.
- There is no way to mark a stretch of the chart and ask what changed in it.
- Selections live only in memory, so a link to "checkout-api, 10:05–10:25" cannot be shared.

The research report of 12 Dec (Datadog template variables, Honeycomb BubbleUp and "no dead
ends") recommends one page that narrows as you select and compares a chosen range with the
service's normal, without writing a query.

## Scope

**In:**

- Selecting a service (chart legend, chart line, service table row) narrows the whole overview
  to it: figures, chart and table. A visible chip shows the selection and clears it.
- Dragging across the chart selects a time range. The selection is shaded and its start, end
  and length are written in words.
- A comparison panel opens for the selection: for each measurement of the selected service (or
  of every service when none is selected), the value in the range against the service's normal,
  with the largest harmful change first.
- Every row of the panel opens the next screen: the service page at that range, or the
  incident that covers it.
- Service and range are kept in the address (`servis`, `baslangic`, `bitis` query keys beside
  the existing `aralik` and `olcum`), so the view can be shared and survives a reload.
- Keyboard and screen reader: the range can be set without a pointer (start and end controls),
  and the panel is announced when it opens.

**Out:** new detectors or models, free-text queries, saved dashboards (saved views already
exist), ranges longer than 24 hours (roadmap piece 5), log or trace data.

**Existing behaviour preserved:** the 1 h / 6 h / 24 h range tabs, metric tabs, line pinning,
workspace and environment scope, the incident detail and its evidence rules.

## Acceptance criteria

- [ ] AC1 — Selecting a service narrows figures, chart and table, shows a clearing chip, and
  writes `servis` to the address; clearing removes it → `auto:test`
- [ ] AC2 — A drag or the keyboard controls select a range inside the shown period; the shaded
  range and its words agree; `baslangic` and `bitis` are written to the address → `auto:test`
- [ ] AC3 — A new read-only endpoint returns, for a service and range, each measurement's value,
  normal, change and score using the same rules as incident evidence (harmful direction only,
  rows without enough history listed apart) → `auto:test`
- [ ] AC4 — The endpoint validates scope, range length (≤ 24 h) and range order and fails closed →
  `auto:test`
- [ ] AC5 — Each panel row links to the service page at that range, and to the incident when one
  covers the range → `auto:test`
- [ ] AC6 — Opening the address with `servis`, `baslangic` and `bitis` restores the same view →
  `auto:test`
- [ ] AC7 — Demo check in TR and EN, light and dark, by pointer and by keyboard → `manual:ui`

## Affected areas

| Area | Planned change |
|---|---|
| backend telemetry | new `telemetry/v1/compare/` read endpoint, `range-compare.v1` |
| backend incidents | the deviation helper shared with the new endpoint, no behaviour change |
| frontend overview | service selection, range brush, comparison panel, address sync |
| frontend service page | accepts `baslangic` and `bitis` to open on a range |
| docs | API contract for `range-compare.v1` |

## Open questions

1. Normal for a range: the 24 hours before the range start without flagged windows, as incident
   evidence uses (proposal), or the same hours on previous days?
2. With no service selected, does the panel compare every service (proposal: yes, grouped by
   service, top three rows each) or ask the reader to pick one first?
3. Should a range selection on the overview also offer "open an incident from this range"? This
   spec proposes no, because it creates state and needs its own audit rules.
