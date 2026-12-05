---
slug: public-landing-page
title: Public product landing page
author: Yasin Serhat Peker
area: frontend
status: done
created: 2026-11-29 20:20
updated: 2026-12-05 10:09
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

## Phase 1b — Blue design refresh (approved by the author on 2026-12-03)

- [x] Self-host Inter (body) and Source Serif 4 (headings) with Latin and Latin Extended subsets; ship OFL licence files.
- [x] Define public colour tokens in `@theme` and switch them for dark mode through `.dark` variable overrides instead of per-class `dark:` values.
- [x] Move landing, contact, language menu and theme toggle from raw hex values to the tokens.
- [x] Recolour the walkthrough illustration in the blue palette; keep orange only for anomaly-moment elements.
- [x] Reduce the four three-card sections to two and add a product-preview section reserved for a real dashboard capture.
- [ ] Add the real dashboard capture at `frontend/public/landing/dashboard-preview.png` (author).
- [x] Show the walkthrough step under the scene as visible text; on phones shrink the scene and pan only for the team step.
- [x] Add Open Graph and Twitter card tags with a generated 1200×630 cover; preload the two Latin font files; follow the operating-system theme until the visitor chooses one.
- [x] Map dashboard colours in `styles.css` and the overview, incident, quality and select components to the shared tokens. Login markup and login styles stay unchanged by request; status colours (red, amber, green) stay literal.
- [x] Raise muted text to at least `#5f6875` (WCAG AA on light surfaces) and add a single-row mobile header with a disclosure menu.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Frontend build | `auto:build` | `npm run build` passed 2026-11-30. |
| Frontend tests | `auto:test` | 11 tests passed 2026-11-30. |
| Design refresh build and tests | `auto:build` | 2026-12-03: `vue-tsc`, `vite build` and 11 Vitest tests passed. |
| Design refresh contrast | `auto:a11y` | 2026-12-03: in-page WCAG check over 46 text elements found no failure in light or dark theme; Inter and Source Serif 4 (normal, italic) loaded. |
| Design refresh layout | `manual:ui` | 2026-12-03: 1440 px light/dark and 375 px viewed in IAB; mobile header is one row, menu opens, closes on Escape and returns focus; no horizontal overflow. |
| Visual and navigation review | `manual:ui` | Desktop landing/contact viewed in IAB; TR/EN, interest preselection, missing-recipient feedback and 390px no-overflow check passed. |

## Closing note — 2026-12-05

Closed during `codebase-cleanup` with open items. The delivered work is merged and later specs built on it. These items were not pursued further.

Open when closed:

- Unauthenticated `/` shows the public page and `/login` shows the form. → `auto:build`
- Login, refresh and logout still work without exposing telemetry on the public page. → `manual:ui`
- Content describes service monitoring, related incidents, evidence and advisory analysis without unsupported claims. → `manual:review`
- Mobile and desktop layouts remain readable and keyboard navigation works. → `manual:ui`
- Turkish and English public pages, contact form, and login labels switch consistently.
- Navbar theme toggle changes public pages, persists the choice, and keeps light as the initial default. → `manual:ui`
- Free-start links open `/contact`; the interest cards select a form topic. → `manual:ui`
- The contact form validates required inputs and accurately explains that the visitor must send the prepared email. Missing contact configuration has an explicit error. → `manual:ui`
- Set the team recipient address in deployment configuration.
- Add the real dashboard capture at `frontend/public/landing/dashboard-preview.png` (author).
