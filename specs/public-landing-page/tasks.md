---
slug: public-landing-page
title: Public product landing page
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-11-29 20:20
updated: 2026-11-30 08:32
---

# Tasks — Public product landing page

## Phase 0 — Probe and gates

- [x] Read frontend rules, auth flow and the reference page.
- [x] Record decisions and baseline behaviour in design.

## Phase 1 — Implement

- [x] Build responsive public page and separate login destination.
- [x] Add Turkish/English copy, a light default with optional dark theme, and use-case links.
- [x] Add access request form with a truthful email-draft flow.
- [x] Preserve authenticated dashboard and logout flow.
- [x] Animate the product preview as an automatic walkthrough with reduced-motion support. Remove playback controls and redundant decorative copy.
- [x] Add a custom public language menu and coordinated scene and content motion.
- [ ] Set the team recipient address in deployment configuration.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Frontend build | `auto:build` | `npm run build` passed 2026-11-30. |
| Frontend tests | `auto:test` | 11 tests passed 2026-11-30. |
| Visual and navigation review | `manual:ui` | Desktop landing/contact viewed in IAB; TR/EN, interest preselection, missing-recipient feedback and 390px no-overflow check passed. |
