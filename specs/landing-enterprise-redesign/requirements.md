---
slug: landing-enterprise-redesign
title: An enterprise landing page with concrete copy, real product views and a security section
author: Yasin Serhat Peker
area: frontend
status: active
verification: full
created: 2026-12-11 16:52
updated: 2026-12-11 19:27
branches: feature/landing-enterprise
---

# An enterprise landing page with concrete copy, real product views and a security section

## Problem

The landing page reads as generic and template-made. Every section is a heading,
one sentence and three equal cards (how it works, feature list, audiences, plans).
Copy repeats "see / in one place / evidence" without saying what SentinelAI does that
other tools do not. There is nothing an enterprise buyer looks for: no security or
data-handling section, no integrations, no account controls (SSO, roles, audit), and
a "Most popular" badge on a plan that no one has bought. The footer is one copyright line.

## Research summary (2026-12-11)

Pages studied: 1password.com, passbolt.com (both named by the requester), incident.io
and honeycomb.io (same product category). The requester chose honeycomb.io as the main
visual reference; see design.md → Visual direction. General principles only; no text, images
or logos are taken from them.

| Pattern | Seen on | Use here |
|---|---|---|
| One specific promise in the hero, a subline that names the reader, two calls to action (talk to us / start free) | all four | yes |
| Real product UI right under the hero | 1Password, Passbolt, incident.io | done in PR #90 |
| Trust strip right after the hero | all four (customer logos) | yes, with **true product facts** instead of logos, since SentinelAI has no public customers |
| Product split into 3–4 named capabilities, each with its own product view | 1Password, incident.io, Honeycomb | yes |
| A dedicated security, privacy and compliance section with specific controls | Passbolt (long), 1Password | yes, the main gap |
| Integrations and "how you connect" in concrete terms | incident.io, Honeycomb | yes |
| Audience pages and comparisons in the menu | Passbolt | no, out of scope |
| Customer stories and analyst quotes | 1Password, incident.io | no, none exist; never invented |
| One closing call to action band and a multi-column footer | all four | yes |

## Scope

**In:**

- **Hero.** Concrete promise and subline. Primary "Demo isteyin / Request a demo",
  secondary "Ücretsiz başlayın / Start free".
- **Fact strip** under the hero screenshot: four short, true facts (see design).
- **Capabilities.** Replace "Nasıl çalışır" and "Panel" with four alternating rows:
  detect, group into one incident, suggest where to look, notify the team. Each row
  has a cropped real screenshot from the demo project, dark and light.
- **Connect in three steps.** One compact row: OpenTelemetry endpoint, project key,
  live check. No code changes.
- **Security and data handling** section: SSO (OpenID Connect), roles and audit trail,
  data minimisation (no request bodies, no personal data, no source code), 3-day raw
  retention by default, suggestions are advisory only. The page makes no statement
  about AI services or where analysis runs (requester decision, 2026-12-11).
- **Integrations** row as plain text names: OpenTelemetry, Slack, Microsoft Teams,
  OpenID Connect.
- **Plans.** Keep three plans; remove the "Most popular" badge; list SSO, roles and
  audit trail under Enterprise only if that matches what the product enforces.
- **FAQ.** Add security and procurement questions; keep the existing ones.
- **Closing CTA band** and a **footer** with Product, Security and Company columns
  linking only to pages that exist.
- **Copy rules** (both languages) recorded in design.md and checked by a test.
- Remove the "Kimler için" audience cards.

**Out:** customer logos, testimonials, analyst badges, compliance certificates
(SOC 2, ISO 27001) or numbers that are not measured; separate audience, comparison
or security pages; a pricing page; any backend change.

## Acceptance criteria

- [x] AC1 `auto:test` — Landing copy (TR and EN) contains none of the banned words in
  design.md → Copy rules, and no badge or claim about popularity, customers or certificates.
- [x] AC2 `auto:test` — Every security and data claim on the page maps to a line in
  design.md → Claim sources.
- [x] AC3 `auto:test` — Every footer and in-page link points to an existing route or anchor.
- [x] AC4 `auto:test` — `npx vitest run` and `npx vue-tsc --noEmit` pass.
- [ ] AC5 `manual` — Landing checked at 1440, 1024 and 375 px in both themes and both
  languages; screenshots match the theme; no layout shift when images load.
- [ ] AC6 `manual` — Keyboard: skip link, menu, FAQ and all CTAs reachable with visible focus.

## Open questions

Resolved 2026-12-11 with the requester:

1. Primary CTA is "Demo isteyin / Request a demo"; "Ücretsiz başlayın / Start free" second.
2. No statement about AI services or where analysis runs.
3. Holdout and evaluation figures stay off the page for now.
4. The footer links only to pages that exist; no privacy or terms placeholders.
