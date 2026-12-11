---
slug: enterprise-readiness
title: Enterprise readiness roadmap: SSO, roles and audit, notifications, real systems, deployment, reliability and compliance
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-12-10 09:22
updated: 2026-12-11 16:00
---

# Tasks — Enterprise readiness roadmap

## Phase 0 — Probe and gates

- [x] Read applicable rules and reference implementation (settings, access, workspaces,
      incidents, tasks, compose).
- [x] Resolve open questions 1–7 with the user (2026-12-11, all recommendations accepted).
- [x] Confirm the five shared gates in `design.md`.

## Phase 1 — Items (each under its own spec)

- [ ] 1. Roles and audit — spec `workspace-roles-and-audit` (draft opened 2026-12-11).
- [ ] 2. Notifications — spec `incident-notifications`.
- [ ] 3. SSO — spec `oidc-single-sign-on`.
- [ ] 4. Real systems and pilot — spec `real-system-onboarding`.
- [ ] 5. Helm deployment — spec `helm-deployment`.
- [ ] 6. Reliability — spec `backup-and-high-availability`.
- [ ] 7. Compliance documents — spec `compliance-documents`.
- [ ] 8. Two-step verification (TOTP) — spec `two-step-verification`.

Delivery order (2026-12-11): `demo-services-decoupling` first, then 1, 2 (Slack and Teams first), 3, 8, 4, 5, 6; 7 alongside.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| SSO | `auto:test`, `manual:ui` | pending: item 3 archive |
| Roles and audit | `auto:test` | pending: item 1 archive |
| Notifications | `auto:test`, `manual:api` | pending: item 2 archive |
| Real systems | `manual:api` | pending: item 4 archive |
| Deployment | `auto:check`, `manual:api` | pending: item 5 archive |
| Reliability | `auto:test`, `manual:api` | pending: item 6 archive |
| Compliance | `manual:ui` | pending: item 7 archive |
| Suites and CI per item | `auto:check` | pending |

- [ ] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: enterprise-readiness`.
