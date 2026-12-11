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

## Phase 0 — Probe and gates

- [x] Read applicable rules and the enterprise roadmap decisions.
- [x] Record all blocking decisions in `design.md`.
- [x] Record verification baselines: backend 378 OK, frontend 164 OK on `core-development` (2026-12-11).

## Phase 1 — Inbox, Slack and Teams, Ayarlar

- [x] Models `NotificationChannel`, `NotificationDelivery`, `UserNotification`,
      `NotificationPreference`; record the migration need.
- [x] Inbox and preference endpoints; member removal and reset clean-up.
- [x] `notifications/`: URL rules, Fernet storage, message builders (tr/en), `emit`, tasks.
- [x] Hooks in `incidents/correlation.py` for open, severity raise, auto and manual resolve.
- [x] Endpoints, `notifications.manage` permission, audit entries, 20-channel limit.
- [x] Settings `SENTINEL_NOTIFICATION_KEY`, `SENTINEL_NOTIFICATIONS_ENABLED`,
      `SENTINEL_PUBLIC_URL`; `.env.example`; compose env; data inventory.
- [x] Daily purge of delivery rows older than 90 days; workspace reset clears both tables.
- [x] Bildirimler page with unread count in the menu; Ayarlar page (Bildirimlerim,
      Bildirim kanalları, Görünüm), by role, both themes and languages.
- [x] Tests for every `auto:test` criterion.
- [ ] Manual check with a real Slack and a real Teams channel (after the live stack has the new tables).
- [ ] Browser check of Bildirimler and Ayarlar by role, both themes and languages (same time).

## Phase 2 — E-mail and signed webhook

- [ ] Opened after phase 1 is merged; its own decisions recorded here first.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Inbox per user and project | `auto:test` | `InboxApiTests`, `FanOutTests`; `backend/sentinel/tests/notifications/test_notifications.py`; backend 403 OK, 2026-12-11 |
| Personal settings | `auto:test` | `InboxApiTests.test_personal_settings` |
| Channel management by role | `auto:test` | `ChannelApiTests`; `test_roles_and_audit` endpoint and rights tables |
| URL host rules | `auto:test` | `UrlRuleTests` |
| URL never returned, logged or audited | `auto:test` | `ChannelApiTests.test_owner_adds_a_channel_and_the_url_never_comes_back` |
| At most once per channel, incident, event | `auto:test` | `FanOutTests`, `DeliveryTests.test_success`, `EmitTests` |
| Message fields only | `auto:test` | `MessageTests` |
| Retry and failure record | `auto:test` | `DeliveryTests` |
| Frontend labels, types, i18n guard | `auto:test` | `frontend/tests/notifications/labels.test.ts`; frontend 167 OK, `vue-tsc` clean, 2026-12-11 |
| Real Slack and Teams delivery | `manual:api` | pending |
| Bildirimler and Ayarlar pages | `manual:ui` | pending |

- [ ] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: incident-notifications`.
