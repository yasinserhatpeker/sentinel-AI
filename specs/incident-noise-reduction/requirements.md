---
slug: incident-noise-reduction
title: Fewer false incidents through active-model precedence, two-window confirmation and automatic resolution
author: Yasin Serhat Peker
area: backend
status: active
verification: full
created: 2026-12-05 14:15
updated: 2026-12-05 17:42
branches: feature/incident-noise-reduction
---

# Fewer false incidents through active-model precedence, two-window confirmation and automatic resolution

## Problem

During clean traffic with no injected fault, the dashboard shows 83 open incidents and none
resolved. Measured on 2026-12-05 over the last 24 hours:

- No Isolation Forest model is active, so live alarms come from the baseline detectors:
  `median_mad` 204 anomalous decisions, `static_threshold` 13.
- Incidents never close by themselves. The oldest open incident started on 2026-11-19.
- 27 of the 54 anomalous runs per service last a single five-minute window.
- Once a model is active again, a baseline anomaly still opens an incident even when the
  active model scored the same window as normal, because correlation takes any anomalous
  decision.

An operator, or the jury on Thursday, sees a system that calls almost everything a fault.

## Scope

**In:**

- **Active-model precedence.** When the active Isolation Forest model scored a service
  window, only that decision counts for incidents. Baseline decisions of that window are
  still stored and shown, but do not open or extend incidents. Without an active-model
  decision the baselines stay the fallback, as today.
- **Two-window confirmation.** A new incident opens only when the same service has a
  counting anomaly in two adjacent five-minute windows. Both decisions are linked. An
  anomaly that joins an already open incident (same service or dependency within
  15 minutes) needs no confirmation.
- **Automatic resolution.** An `open` incident is resolved by the system when every member
  service has three consecutive completed windows after the incident's last anomaly, all
  scored as normal by the counting decision. Missing or unscored windows keep it open. The
  timeline records an `auto_resolved` event with the rule and the windows used.
- Correlation version `incident-correlation.v2` on new incidents.
- A read-only `incident_noise_report` command that replays the old and new rules over stored
  decisions of a past period and prints how many incidents each would open and how many
  would be resolved. It is used to show the effect in the terminal.
- The incident timeline names the new event in Turkish and shows the system actor as
  "Sentinel".

**Out:**

- Any change to detectors, thresholds, models or training.
- Showing model accuracy figures in the dashboard (user decision, 2026-12-05).
- Reopening resolved incidents. A later anomaly opens a new incident, as today.
- Changing the operator status flow or the incident API shape.

**Existing behaviour preserved:** Decisions are stored exactly as today. Operators can still
move incidents to `investigating` and `resolved`. Dependency correlation within 15 minutes
is unchanged. Fault-experiment scoring uses decisions, not incidents, and is unaffected.

## Acceptance criteria

- [x] With an active-model decision for a window, a baseline anomaly of the same window opens
  or extends no incident; without one, baselines still do → `auto:test`
- [x] A single anomalous window opens no incident; two adjacent ones open one incident with
  both decisions linked, also when the windows are correlated out of order or twice →
  `auto:test`
- [x] An anomaly of a service joins an open related incident without confirmation →
  `auto:test`
- [x] An `open` incident is resolved after three consecutive normal windows of every member
  service, with an `auto_resolved` timeline event; a missing window or an anomaly keeps it
  open; an `investigating` incident is not touched → `auto:test`
- [x] Automatic resolution is idempotent under repeated runs → `auto:test`
- [x] `incident_noise_report` writes nothing and reports v1 and v2 incident counts for a
  period → `auto:test`
- [x] Backend suite, frontend tests and build pass; `makemigrations --check --dry-run` reports
  no changes → `auto:check`
- [x] The incident timeline shows "Servis normale döndü, olay kapandı" by "Sentinel" →
  `manual:ui`
- [ ] On the live stack the open-incident count falls and a 10-minute injected fault still
  opens one incident that later resolves by itself → `manual:api`

## Affected areas

| Area | Planned change |
|---|---|
| `backend/demo/incidents.py` | Counting decision per window, confirmation, automatic resolution, v2 version |
| `backend/demo/tasks.py` | Run automatic resolution after correlation in the five-minute task |
| `backend/demo/management/commands/incident_noise_report.py` (new) | Read-only replay of both rules |
| `backend/demo/tests/test_incidents.py` | Tests for precedence, confirmation, out-of-order delivery and resolution |
| `frontend/src/components/dashboard/IncidentWorkspace.vue` | Event name and system actor label |
| `docs/incidents/` | Rule description |

## Resolved questions

Approved by the user on 2026-12-05.

1. `investigating` incidents are not resolved automatically. An operator owns them.
2. Incidents already open are resolved by the new rule when their services are quiet.
3. Confirmation after two adjacent windows and resolution after three normal windows
   (15 minutes). The demo uses 10-minute faults.
