---
slug: auth-transition-and-skeletons
title: Sign-in and sign-out loading screen, and skeletons for slow views
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-12-04 22:58
updated: 2026-12-04 23:04
---

# Design — Auth transition and skeletons

## Approach

- **Session store.**
  - `transition: Ref<"signing-in" | "signing-out" | "restoring" | null>`.
  - `signIn` sets `signing-in` and clears it if the request fails.
  - `signOut` sets `signing-out`.
  - `restore` sets `restoring` only when it really calls the refresh endpoint.
  - `endTransition()` clears the state.
- **Router.** `afterEach` ends:
  - `signing-in` and `restoring` once a dashboard route is reached;
  - `signing-out` once a public route is reached.
  - `restoring` also ends on any public route, for example after the refresh failed.
- **`AuthTransition.vue`.**
  - Teleported veil with fade-in and fade-out.
  - Shows sign-in and sign-out at once, delays a restore by 150 ms and keeps a shown
    screen for at least 2 s after sign-in or sign-out and 600 ms after a restore (open
    question 2, as amended in the decision log).
  - The theme follows `<html>`, so the public and dashboard themes both work.
- **Skeletons.** `LoadingSkeleton` gains small variants (chart panel, detail, flow,
  lines) on the shimmer already in `styles.css`. Each view shows its skeleton when
  `loading && !data`.

## Blocking decisions

### Data ownership and retention

- Status: `not_applicable: no stored data; UI state in memory only`

### Authentication and query visibility

- Status: `confirmed` — no change to auth calls, tokens or route guards' decisions; the
  transition only reflects the existing `signIn`, `signOut` and `restore`.

### Mutation, audit and logging

- Status: `not_applicable: no state-changing server path`

### Telemetry contract and privacy

- Status: `not_applicable: no telemetry, API or external egress change`

### Operational safety

- Status: `confirmed` — rollback is reverting the commit.

## Probe findings

- `LoginView.vue` awaits `session.signIn`, then `router.replace`; the button is only
  disabled meanwhile.
- `TopBar.vue` awaits `session.signOut`, resets scope, then `router.replace("/")`.
- The router guard awaits `session.restore()` with nothing on screen.
- `LoadingSkeleton` is used by `OverviewView` and `IncidentsView` only. Text-only
  loading appears in `ServiceDetailView`, `IncidentMetricPanel`, `IncidentWorkspace`,
  `RhythmBand` and `TelemetryQuality`. `ExperimentsView` shows nothing on first load.

## Rejected alternatives

| Option | Why not |
|---|---|
| Spinner inside the login button | Needs a `LoginView` change. |
| Route-level skeleton for every page | Pages load in parts; per-part skeletons keep loaded parts visible. |

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-04 | Spec opened as draft | Author request: loading screens for sign-in and sign-out, and skeletons for slow views. |
| 2026-12-04 | Spec approved with all four proposals | Author approval. |
| 2026-12-04 | A sign-in lands on Ana sayfa (`dashboardHome` = `/ana-sayfa`); a safe `next` deep link still wins | Author request during implementation. |
| 2026-12-04 | Sign-in and sign-out show the screen at once; only the restore keeps the 150 ms delay | Locally both finish under 150 ms, so the approved delay hid the screen the author asked for. |
| 2026-12-04 | Sign-in and sign-out stay at least 2 s (restore keeps 600 ms); the veil fades in over 420 ms and the card eases up, so clicking "Giriş yap" never cuts abruptly | Author request: deliberately not too fast, no abrupt change. |
| 2026-12-04 | No skeleton for `TelemetryQuality` | The component is not mounted on any page today. |

## Rules consulted

- `AGENTS.md` / `CLAUDE.md`, `specs/README.md`, `frontend/.ai/`
- `specs/dashboard-top-bar/`, `specs/dashboard-sentinel-design/`
