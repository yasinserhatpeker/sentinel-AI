---
slug: landing-enterprise-redesign
title: An enterprise landing page with concrete copy, real product views and a security section
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-12-11 16:52
updated: 2026-12-11 19:27
---

# Tasks — An enterprise landing page with concrete copy, real product views and a security section

## Phase 0 — Probe and gates

- [x] Read applicable rules and the current landing page.
- [x] Research reference sites (recorded in requirements.md).
- [x] Record all blocking decisions in `design.md`.
- [x] Resolve open questions with the requester (approved 2026-12-11: demo first, no holdout figures, no links to missing pages, no AI-service statement).

## Phase 1 — Implement

- [x] Move the capability panel into `components/public/landing/LandingCapability.vue`;
  the rest of the page stays in `LandingPage.vue` (one copy table for both languages).
- [x] Hero copy and CTAs; fact strip.
- [x] Capture cropped screenshots for the four capabilities (dark and light) from the demo
  project with a temporary viewer account, deleted afterwards.
- [x] Capabilities, connect, security, integrations sections.
- [x] Plans without the badge; FAQ additions (SSO, audit trail); closing band; footer.
- [x] Copy-rule, claim and link tests (`tests/views/landing-page.test.ts`).
- [x] Browser check at three widths, both themes, both languages.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| AC1 | `auto:test` | `landing-page.test.ts` → landing copy rules (4 tests) pass, 2026-12-11 19:27 |
| AC2 | `auto:test` | `landing-page.test.ts` → landing claims (2 tests) pass, 2026-12-11 19:27 |
| AC3 | `auto:test` | `landing-page.test.ts` → landing links (2 tests) pass, 2026-12-11 19:27 |
| AC4 | `auto:test` | `npx vitest run`: 180 passed; `npx vue-tsc --noEmit`: clean, 2026-12-11 19:27 |
| AC5 | `manual` | Agent check 2026-12-11 19:27: 1440 px light and dark (TR), 1024 px light (EN), 375 px dark (TR); no horizontal overflow; images match the theme. Requester review pending. |
| AC6 | `manual` | Agent check 2026-12-11 19:27: first Tab reaches the skip link; 34 focusable controls, all with the focus-visible ring class. Requester review pending. |

- [x] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: landing-enterprise-redesign`.
