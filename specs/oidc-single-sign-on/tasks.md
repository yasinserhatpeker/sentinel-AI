---
slug: oidc-single-sign-on
title: Single sign-on with OpenID Connect
author: Yasin Serhat Peker
area: backend
status: active
verification: full
created: 2026-12-11 18:20
updated: 2026-12-11 19:30
branches: core-development
---

## Phase 0 — Probe and gates

- [x] Read applicable rules and the enterprise roadmap decisions.
- [x] Record all blocking decisions in `design.md`.
- [x] Record verification baselines (backend and frontend suites on `core-development`). Backend 403 OK, frontend 167 OK.

## Phase 1 — Implement

- [x] Models `IdentityProvider`, `ExternalIdentity`; record the migration need. Migration needed for both tables; generated locally at the live switch.
- [x] `auth/oidc.py`: issuer checks, discovery cache, PKCE, state cache, token exchange, ID token checks.
- [x] Provider settings endpoint, `sso.manage`, plan check, encrypted secret, audit.
- [x] Start, callback and link endpoints; provisioning, group mapping, refusals.
- [x] Session claims, 8-hour SSO bound on refresh, require-SSO check in workspace resolution.
- [x] Settings `SENTINEL_SSO_KEY`, `SENTINEL_SSO_ALLOW_PRIVATE_ISSUER`; `.env.example`; compose; data inventory; guide.
- [x] Login page SSO entry and error messages; Ayarlar "Kurumsal giriş" section.
- [x] Tests for every `auto:test` criterion, with a local fake provider (keys generated in the test).
- [ ] Manual run against a local Keycloak.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Provider settings by role and plan | `auto:test` | pass: `SettingsTests` (4) |
| Issuer checks | `auto:test` | pass: `test_issuer_must_be_public_https_and_match_discovery` |
| Round-trip checks and refusals | `auto:test` | pass: `SignInTests`: round trip, each failed check, state once, unknown project |
| Provisioning and group roles | `auto:test` | pass: `test_group_mapping_and_only_mapped_groups`, `test_mapping_never_demotes_an_owner` |
| Linking, no email match | `auto:test` | pass: `test_existing_email_needs_linking_then_link_works` |
| 8-hour bound and require SSO | `auto:test` | pass: `SessionTests` (4) |
| Stored provider data | `auto:test` | pass: `test_only_subject_email_and_time_are_stored` |
| Real provider sign-in | `manual:ui` | pending |
| Login and Ayarlar | `manual:ui` | pending |

- [x] Record every automatic command result. 2026-12-11: backend 419 tests OK (403 + 16 SSO), Django check clean; frontend 169 tests OK (+2), vue-tsc clean.
- [ ] Confirm the commit trailer uses `Spec: oidc-single-sign-on`.
