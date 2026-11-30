---
slug: public-landing-page
title: Public product landing page
author: Yasin Serhat Peker
area: frontend
status: active
verification: full
created: 2026-11-29 20:20
updated: 2026-11-29 20:20
branches: feature/operator-incident-access
---

# Public product landing page

## Problem

Unauthenticated visitors see only a login form and cannot understand SentinelAI's purpose or audience.

## Scope

**In:** a Turkish and English public landing page at `/`, a light default with a persistent dark-mode toggle, a separate login view at `/login`, product positioning grounded in implemented monitoring and incident features, use-case links to a public access request page at `/contact`, responsive and keyboard accessible navigation, and direct access to the existing login flow.

**Out:** registration, pricing, public telemetry API, new backend routes, claims about measured accuracy, or automatic remediation. The first access request delivery uses the visitor's email application; it does not claim to submit a request on the server.

**Existing behaviour preserved:** authenticated dashboard, refresh-cookie session restoration, login and logout API contracts.

## Acceptance criteria

- [ ] Unauthenticated `/` shows the public page and `/login` shows the form. → `auto:build`
- [ ] Login, refresh and logout still work without exposing telemetry on the public page. → `manual:ui`
- [ ] Content describes service monitoring, related incidents, evidence and advisory analysis without unsupported claims. → `manual:review`
- [ ] Mobile and desktop layouts remain readable and keyboard navigation works. → `manual:ui`
- [ ] Turkish and English public pages, contact form, and login labels switch consistently.
- [ ] Navbar theme toggle changes public pages, persists the choice, and keeps light as the initial default. → `manual:ui`
- [ ] Free-start links open `/contact`; the interest cards select a form topic. → `manual:ui`
- [ ] The contact form validates required inputs and accurately explains that the visitor must send the prepared email. Missing contact configuration has an explicit error. → `manual:ui`

## Affected areas

| Area | Planned change |
|---|---|
| `frontend/src/App.vue` | Public/login selection. |
| `frontend/src/components/LandingPage.vue` | Public product page. |
| `frontend/src/components/LandingPage.vue` | Tailwind utility classes for public page styles. |
| `frontend/src/components/ContactPage.vue` | Access request form and email composition. |
| `frontend/index.html` | Turkish metadata. |

## Open questions

The team needs to provide a receiving email address for `VITE_CONTACT_EMAIL` before access requests can be delivered. Server-side submission requires a future backend contract.
