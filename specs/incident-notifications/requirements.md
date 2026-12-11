---
slug: incident-notifications
title: Incident notifications: in-app inbox, Slack and Microsoft Teams, and a settings page
author: Yasin Serhat Peker
area: backend
status: active
verification: full
created: 2026-12-11 15:20
updated: 2026-12-11 17:40
branches: core-development
---

# Incident notifications: in-app inbox, Slack and Microsoft Teams, and a settings page

Item 2 of `enterprise-readiness`. Phase 1 covers an in-app notification inbox, Slack,
Microsoft Teams and a new Ayarlar (settings) page. Phase 2 adds e-mail and a signed
generic webhook under this same spec.

## Problem

An incident is visible only to someone who has the dashboard open. A team that lives
in Slack or Teams does not see a new incident until it looks. The enterprise roadmap
asks for incidents to reach the team where it already works.

## Scope

**In (phase 1):**
- **Bildirimler in the side menu.** A page listing the signed-in user's notifications for
  the selected project, newest first, each linking to its incident. The menu item shows
  the unread count. Read one, or mark all as read.
- **Ayarlar page** (new menu item), with three sections:
  - *Bildirimlerim* (every role, per user and project): which events reach my inbox
    and from which severity; in-app notifications on or off.
  - *Bildirim kanalları* (owner and admin edit, others read): the Slack and Teams
    channels below.
  - *Görünüm* (every user): theme and language, the same choices as the top bar, in
    one place.
- Per-workspace notification channels of two kinds, Slack and Microsoft Teams. Each
  channel has a name, an incoming-webhook URL, the events it wants, a minimum severity,
  a message language (Turkish or English) and an on/off switch.
- Events: `incident.opened`, `incident.severity_raised`, `incident.resolved`.
- One message per channel, incident and event, sent after the database commit by a
  Celery task with retry.
- A "send test message" action per channel.
- Owners and admins manage channels; operators and viewers see the list without URLs.
- Each channel shows its last delivery result on the Ayarlar page.

**Out:**
- E-mail and the signed generic webhook (phase 2 of this spec).
- PagerDuty and Opsgenie (through the generic webhook in phase 2, until asked for).
- Slack apps with OAuth, bots, threads or interactive buttons. Incoming webhooks only.
- Per-user Slack or Teams routing, quiet hours, schedules or on-call rotations. Personal
  settings cover the in-app inbox only.
- Browser push or desktop notifications.
- Finding text, metric values, logs or traces in messages.

**Existing behaviour preserved:** incident correlation, resolution and every existing
API stay as they are. Notifications are a side effect after commit; a delivery failure
never changes an incident.

## Acceptance criteria

- [ ] An owner or admin can add, edit, disable, delete and test a Slack or Teams
      channel. Operators and viewers get the list without URLs; changes are refused
      with `forbidden` → `auto:test`
- [ ] A webhook URL is accepted only over HTTPS on the provider's own hosts (Slack:
      `hooks.slack.com`; Teams: `*.webhook.office.com`, `*.logic.azure.com`,
      `*.environment.api.powerplatform.com`). Anything else fails with
      `notification_url_invalid` → `auto:test`
- [ ] The URL is stored encrypted, never returned by the API after creation (only
      the host and its last four characters), never logged and never in an audit
      summary → `auto:test`
- [ ] Opening an incident, raising its severity and resolving it (automatically or by
      a person) each send at most one message per enabled channel that wants that
      event and severity; a retry or a repeated task sends nothing twice → `auto:test`
- [ ] A resolution message is sent only to channels that were told about the opening
- [ ] Messages carry only: workspace name, root service, affected services, severity,
      start time (and resolve time), and a link to the incident in the dashboard →
      `auto:test`
- [ ] A failed delivery retries with backoff (30 s, 2 min, 10 min; Retry-After from a
      429 is honoured) and then records `failed` with a short error code; the channel
      shows the last result → `auto:test`
- [ ] Every channel change and test writes an audit entry; workspace scope holds on
      every query → `auto:test`
- [ ] With `SENTINEL_NOTIFICATIONS_ENABLED=false` nothing is sent; without
      `SENTINEL_NOTIFICATION_KEY` channels cannot be created
      (`notifications_unavailable`) → `auto:test`
- [ ] Each member of a project gets one inbox entry per incident and event that matches
      their own settings; entries are private to that user and project; the unread
      count, read and mark-all-read work → `auto:test`
- [ ] Personal settings are stored per user and project, change only the caller's own
      inbox, and default to every event from `warning` up → `auto:test`
- [ ] A real Slack and a real Teams channel receive a test message and an incident
      message from the local stack → `manual:api`
- [ ] The Bildirimler page, its unread count and the Ayarlar page work for each role in
      both themes and both languages; viewers and operators cannot edit channels →
      `manual:ui`

## Affected areas

| Area | Planned change |
|---|---|
| `backend/sentinel/models/notifications.py` | New `NotificationChannel`, `NotificationDelivery`, `UserNotification`, `NotificationPreference` |
| `backend/sentinel/notifications/` | URL rules, encryption, message builders, dispatcher |
| `backend/sentinel/incidents/correlation.py` | Emit events after commit at open, severity raise, resolve |
| `backend/sentinel/views/`, `urls.py` | Channel CRUD and test endpoints |
| `backend/sentinel/tasks.py` | Delivery task with retry; delivery-record purge |
| `backend/sentinel/workspaces/permissions` | `notifications.manage` for owner and admin |
| `backend/requirements.txt` | `cryptography` for Fernet encryption at rest |
| `docs/security/data-inventory.md` | New tables and the new secret |
| `frontend/src/views/NotificationsView.vue`, `SettingsView.vue`, `frontend/src/notifications/` | Bildirimler and Ayarlar pages |
| `frontend/src/router/index.ts`, `i18n/nav.ts`, side menu | Two menu items, unread count |

## Open questions

Resolved by the user, 2026-12-11:

1. **Where it lives.** Bildirimler goes in the side menu, and a new Ayarlar page lets each
   user customize. (Replaces the Ekip-page recommendation.)

Assumptions awaiting confirmation:

2. **Bildirimler page** is an in-app inbox per user, fed by the same three incident
   events; the menu shows the unread count.
3. **Ayarlar** holds personal inbox settings, the project's Slack/Teams channels (owner
   and admin) and appearance (theme, language). Project name and keys stay on Kurulum.
4. **Message language** for Slack and Teams is chosen per channel, Turkish by default.
