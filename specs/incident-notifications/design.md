---
slug: incident-notifications
title: Incident notifications: in-app inbox, Slack and Microsoft Teams, and a settings page
author: Yasin Serhat Peker
area: backend
status: active
verification: full
created: 2026-12-11 15:20
updated: 2026-12-11 20:10
branches: core-development
---

## Approach

1. **Events.** `incidents/correlation.py` already has one place for each change:
   - opening (the two call sites that write the `opened` timeline event);
   - severity raise (`_link`);
   - automatic resolution (`resolve_quiet_incidents`);
   - manual status change (`transition_incident`; only a change to resolved notifies).

   Each calls `notifications.emit(incident, event)`. That function registers
   `transaction.on_commit` to queue a Celery task for the incident ID and event, so a
   rolled-back transaction sends nothing.
2. **Inbox.** The same task writes one `UserNotification` per project member whose
   `NotificationPreference` wants the event and severity (default: all three events from
   `warning` up). The unique key is `(user, incident, event, severity)`. Rows hold IDs and
   the event only; the page reads the incident's current title fields through the
   existing incident API rules. Unread count: `read_at IS NULL`, shown as "99+" above 99.
   The dashboard layout asks for it once a minute while the tab is visible. The overview
   refresh only runs on its own page, so it could not carry the count.
3. **Fan-out to channels.** The task loads the workspace's enabled channels that want the event and
   whose minimum severity is met. It creates one `NotificationDelivery` row per channel
   with a unique key `(channel, incident, event, severity)`. If the row already exists,
   the task stops for that channel. This is the idempotency key, and it allows a second
   `severity_raised` when warning goes to critical.
4. **Delivery.** One task per delivery row:
   - it posts the message with a 5 s timeout, no redirects and a 64 KiB response cap;
   - success sets `sent`;
   - 429 and 5xx retry at 30 s, 2 min and 10 min (or the Retry-After value);
   - any other 4xx is final;
   - after the last try the row is `failed` with a short code such as `http_404`,
     `timeout` or `tls`.
5. **Resolution rule.** `incident.resolved` goes only to channels that have a `sent`
   `incident.opened` row for that incident, so nobody is told about the end of
   something they never saw.
6. **Messages.**
   - Slack: Block Kit with a header, a fields section and a button linking to the incident.
   - Teams: an Adaptive Card 1.4 inside the `message` envelope that Teams Workflows
     webhooks accept.
   - Both are built from a single, fixed list of fields; plain text only, no markdown
     taken from service names.
   - The link is `SENTINEL_PUBLIC_URL` + `/olaylar/<id>`.
   - Text in Turkish or English, per channel.
7. **Secrets.**
   - The webhook URL is the secret (it embeds the token).
   - It is encrypted with Fernet under `SENTINEL_NOTIFICATION_KEY` (env, 32-byte
     urlsafe base64) and decrypted only inside the delivery task.
   - The API returns `url_hint` (host plus last four characters).
   - Key rotation: `SENTINEL_NOTIFICATION_KEY` may hold a comma-separated list (MultiFernet).
8. **Kill switch.** `SENTINEL_NOTIFICATIONS_ENABLED` (default true) stops all sending,
   test messages included. The in-app inbox is not affected; it sends nothing outside.
9. **Frontend.**
   - Two menu items: Bildirimler (with the unread count) and Ayarlar.
   - Ayarlar has three sections: Bildirimlerim, Bildirim kanalları and Görünüm.
   - Görünüm writes the existing local theme and language preferences, so the top-bar
     toggles and this page always agree.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Scope, source and retention/deletion behaviour:
  - All four tables belong to one workspace; inbox rows and preferences also belong to
    one user.
  - Channels live until deleted. Deleting a channel deletes its deliveries.
  - Delivery and inbox rows are kept 90 days, then purged by the daily task.
  - Removing a member deletes their inbox rows and preference for that project.
  - A workspace reset deletes all four.
- Migration required: yes. `NotificationChannel`, `NotificationDelivery`,
  `UserNotification` and `NotificationPreference` are new. Per
  CLAUDE.md, agents do not generate migration files; local Docker generates them.

### Authentication and query visibility

- Status: `confirmed`
- Access mode and scope: JWT session with the selected workspace, as for every dashboard
  API. Channels: read for every role; the URL is never returned. Inbox and preference:
  only the caller's own rows, always filtered by user and workspace.
- Denial behaviour: changes and tests without `notifications.manage` → 403 `forbidden`;
  another workspace's channel → 404.

### Mutation, audit and logging

- Status: `confirmed`
- State-changing paths: create, update, delete and test of a channel; personal preference
  change; marking inbox entries read.
- Audit and safe logging decision:
  - Audit actions are `notification.channel_created`, `_updated`, `_deleted` and
    `_tested`.
  - The summary holds the channel ID, kind, name, events, minimum severity and enabled
    flag; never the URL.
  - Delivery logs carry the channel ID, incident ID, event, status and error code only.
  - Personal preference changes and read marks are not audited: they affect only the
    caller's own view, and auditing every read would flood the trail.

### Telemetry contract and privacy

- Status: `confirmed`
- Schema/version and cardinality controls: no telemetry schema change. Message builders
  are versioned as `notification-message.v1`.
- Redaction and external-egress decision: the enterprise egress rule applies. Messages
  carry the workspace name, root and affected services (capped at 10), severity, times
  and a link. They carry no metric values, finding text, logs or traces.
  The destination is limited to the provider host list, which also blocks requests to
  internal addresses.

### Operational safety

- Status: `confirmed`
- Retry/idempotency, fault-injection controls and rollback:
  - Retry and idempotency work as described in the approach.
  - Sending is on commit and asynchronous, so the incident path never waits on Slack or
    Teams.
  - Rollback: set `SENTINEL_NOTIFICATIONS_ENABLED=false`, or disable a channel.
  - Fault experiments in the demo workspace produce real incidents, which notify like any
    other. The workspace name ("Demo") is in every message.

## Probe findings

- `backend/sentinel/incidents/correlation.py`: open (lines 250, 262), severity raise in
  `_link` (208), automatic resolution (340), manual status change (368). Each already
  writes a timeline event, so these are the hook points.
- `backend/requirements.txt`: no HTTP client library and no `cryptography`. Delivery uses
  `urllib.request`, as the rest of the backend does; `cryptography` is added for Fernet.
- No public base URL setting exists; `SENTINEL_PUBLIC_URL` is new (default
  `http://localhost:5174`).
- `frontend/src/i18n/nav.ts`: the menu has 8 items; Bildirimler and Ayarlar make 10.
- `frontend/src/composables/public-preferences.ts`: theme and language are already kept
  in the browser and shared with the top bar; Görünüm reuses them.

## Rejected alternatives

| Option | Why not |
|---|---|
| Slack app with OAuth and bot token | Needs a published app and token refresh; incoming webhooks are enough for posting |
| Legacy Office 365 connectors for Teams | Being retired by Microsoft; Teams Workflows webhooks replace them |
| Send synchronously in the correlation transaction | Slack or Teams latency would slow detection, and a rollback could still have sent |
| Store webhook URLs in plain text | The URL is a bearer credential for the channel |
| Allow any HTTPS URL | Opens server-side requests to internal hosts; the generic webhook in phase 2 gets its own rules |

## API and data contract

- Endpoints (workspace from the session):
  - `GET /api/notifications/v1/channels/`: list.
  - `POST /api/notifications/v1/channels/`: `{kind, name, url, events, min_severity,
    language, enabled}`.
  - `PATCH /api/notifications/v1/channels/<id>/`: all fields optional; a new `url`
    replaces the old one.
  - `DELETE /api/notifications/v1/channels/<id>/`.
  - `POST /api/notifications/v1/channels/<id>/test/`: sends a test message now; returns
    `{status, error_code}`.
- Channel response: `id`, `kind` (`slack`|`teams`), `name` (≤ 64), `url_hint`, `events`
  (subset of the three), `min_severity` (`warning`|`critical`), `language` (`tr`|`en`),
  `enabled`, `last_delivery` (`{status, event, at, error_code}` or null), `created_at`,
  `updated_at`.
- Inbox (own rows only):
  - `GET /api/notifications/v1/inbox/?unread=1&cursor=`: 50 per page. Each item has
    `id`, `incident_id`, `event`, `severity`, `root_service`, `created_at` and
    `read_at`.
  - `GET /api/notifications/v1/inbox/unread-count/` returns `{count}`.
  - `POST /api/notifications/v1/inbox/read/` takes `{ids}` or `{all: true}`.
- Preference: `GET`/`PUT /api/notifications/v1/preferences/` with
  `{in_app_enabled, events, min_severity}`.
- Limits: 20 channels per workspace.
- Error codes:
  - `notification_url_invalid`
  - `notification_channel_limit`
  - `notification_events_invalid`
  - `notifications_unavailable`
  - `notifications_disabled`
- Compatibility: additive only.

## Impact analysis

- Changed: incident correlation gains four after-commit calls. There is a new app
  module, new tables, new endpoints and a section on the Ekip page.
- Possibly affected: correlation tests (Celery runs eagerly in tests; channels are absent
  unless a test creates them), workspace reset and the data inventory test.
- Risk: noisy channels during fault experiments. Mitigated by the minimum-severity
  setting and per-event choice.
- Recommendation: proceed.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-11 | Slack and Teams first through incoming webhooks; e-mail and signed webhook in phase 2 | User decision in `enterprise-readiness`; webhooks need no app approval |
| 2026-12-11 | Bildirimler in the side menu and a new Ayarlar page where each user customizes | User decision |
| 2026-12-11 | Unread count polled by the layout every 60 s (visible tab only) | The overview refresh exists only on the overview page |
| 2026-12-11 | A bell in the top bar with the unread count and a panel of the newest six; new notifications since the last check show once as an in-app notice with "Göster"; polling every 30 s | User asked for a navbar bell and an in-app notice |
| 2026-12-11 | Dark theme moved from navy toward near-black neutral surfaces (page `#0a0c10`, card `#16191f`) | User asked for a darker, less navy dark mode |
| 2026-12-11 | The opening message carries the severity after the opening links; no separate raise in the same transaction | Avoids two messages for one opening |
| 2026-12-11 | Demo inbox also reaches the superuser and legacy operators | They are the people who see the demo workspace |
| 2026-12-11 | Idempotency key `(channel, incident, event, severity)` | At most once per incident and event, while still telling a raise to critical |

## Rules consulted

- `CLAUDE.md`, `specs/README.md`
- `backend/.ai/` rules
- `specs/enterprise-readiness/design.md` (scope, audit, secrets, egress, operational safety)
