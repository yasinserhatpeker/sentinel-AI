---
slug: public-landing-page
title: Public product landing page
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-11-29 20:20
updated: 2026-11-30 08:32
---

# Design — Public product landing page

## Approach

Use a light-default, Tailwind-based Vue view for visitors with a persisted dark theme controlled from the public navbar. A clear headline, example interface, three-step workflow, audience section and three use-case cards explain the product. Every free-start link opens a separate access request page with a two-column product explanation and form. The login link points to the existing form. All product examples are marked illustrative and make no live API call. Public pages and login labels support Turkish and English.

The product preview walks through service status, an incident, and its supporting measurements. It changes every six seconds while visible and the tab is active. There are no playback or scene-selection controls. Autoplay stays off when reduced motion is requested. The preview uses plain-language labels and omits decorative markers, fake environment details, static header timestamps and example badges.

The preview has horizontal scene transitions, sequential content entrance, an active navigation state and a subtle alert highlight. Its timer stops when hidden. The public language control is a custom menu shared by landing and contact pages: the closed trigger says `Dil` or `Language`, with Turkish and English choices inside. Escape and outside interaction close the menu.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed: form data stays in browser state until the visitor sends a drafted email; the app does not store it`
- Migration required: no

### Authentication and query visibility

- Status: `confirmed`
- Access mode and scope: static page public; protected dashboard remains behind the existing JWT session.
- Denial behaviour: failed refresh shows the public page or login form according to path.

### Mutation, audit and logging

- Status: `confirmed: no server mutation; mailto drafts a message in the visitor's email client, and the interface never claims delivery`

### Telemetry contract and privacy

- Status: `confirmed`
- Schema/version and cardinality controls: no telemetry request on public page.
- Redaction and external-egress decision: no external assets or analytics. Form fields go only to the configured team mailbox when the visitor manually sends the email.

### Operational safety

- Status: `confirmed`
- Retry/idempotency, fault-injection controls and rollback: UI-only change, no fault or model process touched.

## Probe findings

- `frontend/src/App.vue` currently renders login whenever the access token is absent.
- Existing auth module provides login, refresh and logout; public registration is absent.
- 1Password's current home page uses an immediate product statement, primary actions, grouped capability sections and audience links. SentinelAI follows that information order with its own visual system and truthful copy.

## Design refresh decisions (2026-12-03)

- Colour is semantic: blue and navy describe the product and normal flow; orange appears only when the walkthrough shows an anomaly (deviation badge, fault ring, alert packets, scan arc).
- Tokens live in `frontend/src/styles.css` `@theme`; `.dark` overrides the same variables, so components carry one class per role.
- Fonts are self-hosted from Fontsource builds (OFL) in `frontend/public/fonts`; no third-party font request is made.
- The product-preview section shows a real dashboard capture placed by the author at `frontend/public/landing/dashboard-preview.png`. Until it exists, the section shows a neutral frame and no invented metrics.
- Scope is the public pages only; dashboard screens keep their current styles until a separate refactor.

## API and data contract

None. Existing `/api/auth/*` endpoints remain unchanged.

## Impact analysis

- Changed: first unauthenticated screen, login navigation, public language preference and contact request route.
- Possibly affected: session restoration and logout destination.
- Risk: visitors may mistake illustrative interface values for live metrics; preview is explicitly marked illustrative. The recipient must be supplied through `VITE_CONTACT_EMAIL`; an absent value produces a visible error. The email client may be unavailable, so future server-side submission is a separate product decision.

## Rules consulted

- `AGENTS.md`
- `specs/README.md`
- `frontend/.ai/frontend-ai-rules.md`
- `frontend/.ai/project-conventions.md`
