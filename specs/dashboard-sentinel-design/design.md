---
slug: dashboard-sentinel-design
title: Apply the Sentinel design canvas to the dashboard
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-12-04 21:32
updated: 2026-12-04 21:48
---

# Design — Apply the Sentinel design canvas to the dashboard

## Approach

**Reference.** The approved canvas is <https://claude.ai/artifact/KuMidDcG88HhBarZAUq9PL>.
It supersedes the first canvas linked from `dashboard-redesign` for visual language and
copy. That spec's router, stores, series endpoint and data rules stay as they are. Colours
map to existing `@theme` tokens in `frontend/src/styles.css`. The only new tokens are the
canvas's slow-state orange (`#c06a24` glyph, `#8a4a17` text) and the dark band colour
(`#17283c`), if no existing token matches.

**Copy rules (`analysis/copy.ts`, tested).**

- The owl is "Sentinel". No operator-facing string contains "AI", "yapay zeka" or
  "Isolation Forest".
- Fault and detector-agnostic technical terms stay English. Fault labels come from one map:
  High latency, Error burst, Database slowdown, Queue backlog, CPU spike,
  Database query load, Memory pressure, Task failure.
- No question-form or slogan headings. Page `h1`s are visually hidden; section `h2`s are
  short nouns.
- Serif (`Source Serif 4`, already loaded for landing) only for sentences Sentinel "says".

**Shared components (`components/dashboard/`).**

- `StatusGlyph`: 18×12 SVG plus text. The three states are:
  - normal: blue beat path;
  - slow or degraded: orange beat path;
  - silent: grey dashed line.
  The text label is always present.
- `SentinelPanel`: owl (breathe and blink), serif sentence, context line, optional
  "Önerisi" box and action link, on `DriftShapes`.
- `DriftShapes`: the landing `.scene` / `.shapes` pattern, `light` and `dark` variants,
  `aria-hidden`.
- `SegmentedTabs`: a `role="tablist"` with a sliding indicator, arrow-key navigation and
  `aria-selected`.
- `UndoToast`: `role="status"`, a 5 s timer bar and a "Geri al" button.
- `HoverChart`: a series line with a normal-range band, a pointer read-out (time plus
  "Normal aralıkta" or "Normalin üstünde") and a keyboard-focusable equivalent.
- Restyled: `RhythmBand` (draw, sweep and live-dot animation, plus a qualitative row),
  `ServiceRhythmCard` (role line, glyph, sparkline redraw on hover), `ConfirmDialog`
  (pop-in).
- Motion lives in `styles.css` keyframes copied from the canvas. One
  `@media (prefers-reduced-motion: reduce)` block disables all of them.

**Rule modules (pure, unit-tested).**

- `telemetry/service-roles.ts`: a fixed Turkish role line for the five demo services
  (`orders-api`, `payments-api`, `inventory-api`, `notifications-api`, `reporting-worker`).
  Unknown services show no role line.
- `telemetry/service-view.ts` (`rhythmLabels`): qualitative labels from overview data and
  the last-hour system beats (rules confirmed 2026-12-04 against `overview.v3`):
  - Trafik: the average of the last 15 minutes compared with the hour's median. Below 50 %
    is "Her zamankinden az", above 150 % is "Her zamankinden fazla", otherwise "Her zamanki
    gibi". With no data at all it shows "Veri gelmiyor".
  - Hatalar: a degraded service with `error_rate_percent` ≥ 1 shows "<service>'de artış";
    otherwise "Artış yok". With no known error rate it shows "—".
  - Yanıt süresi: when `slowest_service` is also degraded, "<service>'de yavaş"; otherwise
    "Normal". With no latency data it shows "—".
  - Açık olay: `open_incidents`, or "—" while unknown.
- `analysis/sentinel-finding.ts` (`deviationLevel`): maps decision severity to a three-step level.
  - `critical` → "Çok belirgin" (3)
  - `warning` → "Belirgin" (2)
  - other → "Hafif" (1)
  The level shown for an incident is the maximum over its member decisions.
- `analysis/sentinel-finding.ts` (`detectorsAgree`): the "iki ayrı yoldan baktı" line renders only when
  member decisions in the same `window_start` come from two or more `detector_type` values.
- `analysis/fault-presets.ts`: severity presets per fault parameter, inside server
  bounds. Allowed services are filtered per fault the same way the server validates
  (Queue backlog and Task failure only on `reporting-worker`; Database query load only on
  `inventory-api`). Duration presets are 1, 5 and 10 minutes (60, 300 and 600 s).

  | Parameter | Hafif | Orta | Güçlü |
  |---|---|---|---|
  | `delay_ms` (50–5000) | 300 | 1200 | 3000 |
  | `error_probability` (0.05–1) | 0.1 | 0.3 | 0.6 |
  | `burn_ms` (50–1000) | 200 | 500 | 900 |
  | `query_count` (10–100, int) | 20 | 50 | 90 |
  | `memory_mb` (8–64, int) | 16 | 32 | 56 |

**Screens.**

- **Layout.** A sidebar of links (not buttons) with `aria-current`. Olaylar shows "N açık"
  from the incidents store; nothing is shown at zero or while loading. The account block
  shows the signed-in username from the session store.
- **Genel durum.** The Sentinel sentence comes from the existing `owl-status.ts` rules,
  reworded to the canvas voice.
  - The "Önerisi" box appears only when the highest-priority open incident has an
    `analysis_status` of `complete`. The view then reads that incident's detail (already
    in the incidents store) and shows `result.next_steps[0]` verbatim, with an
    "Sentinel'in önerisi →" link to the incident.
  - Below it: the rhythm band and service cards.
- **Olaylar.** Tabs: Tümü / Açık / İncelemede / Çözüldü. List rows show status, time,
  service and a short title from `incident-story.ts`, plus "Sentinel'in önerisi var" when
  `analysis_status == complete`.
  Detail page:
  - The story paragraph.
  - Sentinel finding panel, highlighted on a dark `DriftShapes` background. It shows the
    detection time, a plain explanation (template), the deviation level meter, the
    agreement line, and the suggestion.
    - While the analysis is pending: "Sentinel düşünüyor…", or the busy-provider message.
    - When complete: steps revealed progressively (CSS/JS reveal of the already received
      text; no streaming API).
    - Note: "Yalnızca olayın özeti gönderildi, kişisel veri yok."
    - "Yeniden öner" button.
  - Metric chart with the observed range.
  - Evidence table: Ölçüm / Şimdi / Normalde / Değişim. "Şimdi" comes from the context
    metrics; "Normalde" is the observed p10–p90 range of the 60 minutes before.
  - "Karar kaydı" as a `<details>` element with decision IDs, detector type and version,
    model version, configuration version and correlation rule.
  - Affected services as links.
  - Actions.
- **Status actions.** "İncelemeye al" is held for 5 s with an `UndoToast`. "Geri al"
  cancels it; route leave or unmount flushes it immediately. "Çözüldü olarak işaretle"
  opens the confirm dialog. Its body reads: "Sorun geri dönerse Sentinel yeni bir olay
  açar." After confirmation the request is sent immediately, followed by an informational
  toast with no undo.
- **Servis detayı.** The layout is a service switcher (links), then the header, then
  `SegmentedTabs` for 1 h, 6 h and 24 h (buckets 1 m, 5 m and 15 m on
  `telemetry-series.v1`), then the Sentinel sentence, then three `HoverChart`s. After the
  charts come the dependency chain and the recent incidents.
  - The response-time, error and traffic metrics are named in `series.ts`.
  - The dependency chain shows neighbours from `overview.dependencies`. External systems
    are never invented.
  - Recent incidents come from the existing `service` filter on the incident list.
  - `/anomaliler` and `/anomaliler?karar=<id>` redirect to the decision's service detail.
    The rhythm-band links are updated accordingly.
- **Deneyler.** The page has three parts: the fault cards and form, then the live run
  panel, then the previous experiments.
  - Form: fault cards, service select, segmented severity and duration, a local-only note
    and a start button. The existing confirmation before start is kept.
  - Live run panel: the owl, a headline and a mini rhythm with the hot beat.
  - The panel's timeline steps are derived from the experiment status, the first matching
    decision and incident membership (as in `dashboard-redesign`). The steps are: started,
    measurements, Sentinel catches the deviation, incident opened, "Öneri istenebilir",
    ended.
  - Previous experiments state the outcome from evaluations: "Sentinel bir dakikada
    yakaladı", "Sentinel hemen yakaladı" or "Sentinel fark etmedi".

**Backend.** `IncidentListView` annotates the latest analysis status with a `Subquery` on
`IncidentAnalysis` ordered by `-created_at`. It is emitted as `analysis_status` on list
items only. The detail payload is unchanged.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Scope, source and retention/deletion behaviour: no new persisted data. The new field is
  derived from existing `IncidentAnalysis` rows. Pending status changes live only in
  component memory. No new `localStorage` keys.
- Migration required: no.

### Authentication and query visibility

- Status: `confirmed`
- Access mode and scope: unchanged. All routes use the existing `IsDashboardUser` session.
  The list field follows the list's existing environment and service scope.
- Denial behaviour: unchanged (401 redirects to `/login?next=`; 403 shows an in-page
  state).

### Mutation, audit and logging

- Status: `confirmed`
- State-changing paths: no new endpoints. Status changes reuse
  `POST /incidents/v1/<id>/status/`, and the actor is recorded by `transition_incident`.
  New: a client-side 5 s hold before "İncelemeye al" is sent (approved 2026-12-04).
- Audit and safe logging decision: no AI output, tokens or telemetry in console or
  analytics. The held request is not logged until sent.

### Telemetry contract and privacy

- Status: `confirmed`
- Schema/version and cardinality controls: `incidents.v1` gains one additive nullable enum
  field on list items. No other contract change.
- Redaction and external-egress decision: no new egress. The suggestion is the already
  stored advisory result. Its first next step is shown verbatim and nothing else from it
  appears on the overview.

### Operational safety

- Status: `confirmed`
- Retry/idempotency, fault-injection controls and rollback:
  - Fault creation stays local-only and server-validated. Presets only pre-fill values
    the server already bounds.
  - The held status change is sent at most once (flush on unmount, cancel on undo).
  - Rollback is reverting the branch; there is no schema change.

## Probe findings

- `backend/demo/views.py:199` — `_incident_data` exposes `analysis` only in detail.
  The list lacks it, so a suggestion marker needs the additive field or N detail calls.
- `backend/demo/views.py:523` — `overview.v3` carries `dependencies` as a fixed chain
  `orders → payments → inventory → notifications → reporting`. The canvas's "Ödeme
  sağlayıcısı" node does not exist in the data.
- `backend/demo/incidents.py:125` — the transitions have no reverse, so undo cannot be a
  server call.
- `backend/demo/faults.py:56` — each fault has exactly one parameter with fixed bounds,
  and three faults are restricted to one service. `serializers.py:240` bounds duration
  to 15–600 s.
- `backend/demo/models.py:135` — decision severity is `normal | warning | critical`.
- `backend/demo/incident_analysis.py:52` — the incident context carries allowlisted metrics
  per decision, which is the source for "Şimdi".
- `frontend/src/views/` — `AnomaliesView.vue` and `GuideView.vue` still exist; the guide is
  handled by `dashboard-redesign` Phase 3.

## Rejected alternatives

| Option | Why not |
|---|---|
| Add a reopen / back-to-open transition for real undo | Changes the incident state machine and audit semantics for a UI nicety. |
| Ask the LLM for the overview sentence or rhythm labels | Status must be deterministic and instant; LLM output stays advisory. |
| Auto-request analysis when an experiment opens an incident | Breaks the "on user action only" rule and spends provider quota. |
| Fetch every incident detail to mark suggestions in the list | N requests per list load; one additive field is cheaper and scoped. |
| Show canvas example data where the backend has none | Misleads operators; elements without data are omitted. |

## API and data contract

- `GET /api/incidents/v1/` list items: add
  `"analysis_status": null | "pending" | "complete" | "failed"`. The value is the latest
  analysis by `created_at`. The field is additive and the schema version is unchanged.
- No other endpoint changes.

## Impact analysis

- Changed: four dashboard views, the layout, shared dashboard components, `styles.css`
  motion, one list serializer path.
- Possibly affected: existing view and component tests (copy assertions), the
  `/anomaliler` deep links, and the `dashboard-redesign` Phase 2 task list.
- Risk: motion cost on low-end machines (mitigated by reduced motion and
  transform/opacity-only animation). Copy drift back to "AI" (mitigated by the copy test).
- Recommendation: implement in four commits, one per screen, after the shared components.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-04 | Revised canvas is the visual reference for the dashboard | Approved by the author during design review. |
| 2026-12-04 | Owl is named Sentinel; technical fault names stay English | Author request. |
| 2026-12-04 | Evidence "Normalde" is the median of the hour before the incident, read from `telemetry-series.v1` only for fields on the same scale (p95 latency, CPU, memory, query p95, queue depth). Error rate and request count show "—" rather than a mismatched baseline. | Never invent a baseline. |
| 2026-12-04 | "Karar kaydı" shows the raw `detector_type` identifier in code style, not a product name | The decision record stays traceable while prose never says "Isolation Forest". |
| 2026-12-04 | Role lines follow the canvas except where the canvas text is not true for the demo (no bank, no nightly schedule) | Never invent data. |
| 2026-12-04 | Previous experiments and outcomes are scoped to the selected service; outcomes come from `evaluations.v1` and are omitted when that endpoint is not available to the user | Existing scope and permissions stay as they are. |
| 2026-12-04 | `/olaylar` opens the first listed incident; the top header bar is replaced by the sidebar account block (with the guide link) | Matches the canvas layout. |
| 2026-12-04 | Spec approved with all five proposals (Phase 2 takeover, held undo, fixed role map, presets only, "Öneri istenebilir") | Author approval. |

## Rules consulted

- `AGENTS.md` / `CLAUDE.md`
- `specs/README.md`
- `frontend/.ai/` (rules, conventions, templates)
- `specs/dashboard-redesign/` (requirements, design, tasks)
