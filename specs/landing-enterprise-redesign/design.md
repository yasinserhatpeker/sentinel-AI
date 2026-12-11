---
slug: landing-enterprise-redesign
title: An enterprise landing page with concrete copy, real product views and a security section
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-12-11 16:52
updated: 2026-12-11 19:27
---

# Design — An enterprise landing page with concrete copy, real product views and a security section

## Approach

Rebuild `frontend/src/components/public/LandingPage.vue` section by section on the
Geist and screenshot work from PR #90. The repeated capability panel is its own
component (`components/public/landing/LandingCapability.vue`); the other sections
appear once each and stay in the page file next to their copy.

Page order:

1. Header: logo, Ürün, Güvenlik, Planlar, SSS; Giriş yap; Demo isteyin.
2. Hero: heading with one accent word, subline, two CTAs, overview screenshot
   on a soft blue wash.
3. Fact strip (4 items, one line each, no icons needed).
4. Capabilities: four large split panels (tinted half with a cropped product view,
   text half), alternating sides.
5. Connect in three steps.
6. Security and data handling (two columns: controls list, data list).
7. Integrations (text names).
8. Plans.
9. FAQ.
10. Closing CTA band.
11. Footer (3 columns + copyright).

Draft hero copy (TR / EN), to be refined with the requester:

- "Servisleriniz yavaşladığında nedenini dakikalar içinde bulun." /
  "Find out why a service slowed down, in minutes."
- Subline: "SentinelAI servis ölçümlerinizi izler, birbiriyle ilgili sapmaları tek bir
  olayda toplar ve ekibinize önce nereye bakacağını gösterir." /
  "SentinelAI watches your service measurements, groups related deviations into one
  incident and shows your team where to look first."

Draft fact strip:

- Kod değişikliği olmadan OpenTelemetry ile bağlanır / Connects through OpenTelemetry, no code changes
- İstek gövdesi ve kişisel veri saklanmaz / No request bodies or personal data stored
- Ham ölçümler varsayılan olarak 3 gün sonra silinir / Raw measurements deleted after 3 days by default
- Tek oturum açma, roller ve denetim kaydı / Single sign-on, roles and audit trail

## Visual direction: Honeycomb-style (requester choice, 2026-12-11)

The requester liked honeycomb.io most. Principles taken from it (no text, images,
illustrations or brand colours are copied):

- **Light first.** White page, a soft blue wash behind the hero that fades to white.
  Dark theme stays and follows the same layout with the near-black tokens.
- **No eyebrow labels.** Removed at the requester's review (2026-12-11): the small labels
  above headings read as template copy. Headings stand on their own.
- **One accent word per heading** in the brand blue, as the hero already does.
- **Colour tints across the page.** Four tints (blue, green, amber, violet), each with a
  soft ground and a stronger mark colour, in `styles/public.css`. Used by the capability
  panels, the connect block (green), the security cards (violet, blue), the integration
  tiles (one each), the plan check marks and the closing band (amber).
- **Large split panels for capabilities.** Each capability is one wide rounded panel:
  one half is a tinted area with a cropped real product view on it, the other half is a
  heading and two sentences. Panels
  are stacked one after another and stay static (no sticky or scroll effects).
- **Outcome headings, then specifics.** A verb heading ("Fark edin", "Bir arada görün",
  "Nereden başlayacağınızı bilin", "Ekibinize haber verin") followed by concrete
  product facts. Numbers only when measured or documented.
- **Buttons.** Two calls to action side by side, filled and outlined, small radius
  (6 px) instead of pills, sentence case.
- **Closing band** with a statement heading and the same two buttons.

## Copy rules

- Say what the product does with nouns from the product: servis, ölçüm, olay, sapma,
  yanıt süresi, ekip. Every sentence must be checkable against the product.
- Banned words (both languages): "yapay zekâ destekli", "AI-powered", "sorunsuz",
  "seamless", "güçlendirin", "empower", "unlock", "kilidini açın", "devrim", "revolution",
  "next-generation", "yeni nesil", "tek tıkla", "world-class", "dünya standartlarında",
  "best-in-class", "game-changer".
- No popularity, customer, certificate or performance claim without a source line below.
- Headings are statements in sentence case; no question headings, no exclamation marks,
  no emoji, no gradient text.
- At most one emphasis colour span per heading.
- No three-equal-cards layout repeated in consecutive sections.

## Claim sources

| Claim | Source |
|---|---|
| No code changes with OpenTelemetry | `docs/guides/` setup guide, Kurulum page |
| No request bodies or personal data | `docs/` data inventory |
| Raw measurements deleted after 3 days by default | `docs/telemetry/feature-pipeline.md` (`RAW_TELEMETRY_RETENTION_DAYS`, default 3) |
| SSO (OpenID Connect) | spec `oidc-single-sign-on` (PR #87) |
| Roles and audit trail | spec `workspace-roles-and-audit` (PR #82) |
| Slack and Microsoft Teams | spec `incident-notifications` (PR #86) |
| Suggestions are advisory | CLAUDE.md invariant; FAQ answer |
| No access to customer source code | architecture: telemetry only (`demo-services-decoupling`) |

## Blocking decisions

### Data ownership and retention

- Status: `not_applicable: frontend copy and layout only; no data is stored or changed`
- Migration required: no

### Authentication and query visibility

- Status: `not_applicable: public page, no API calls added`

### Mutation, audit and logging

- Status: `not_applicable: no state-changing path`

### Telemetry contract and privacy

- Status: `not_applicable: no telemetry change; screenshots contain demo data only`

### Operational safety

- Status: `not_applicable: static page; rollback is a revert`

## Probe findings

- `frontend/src/components/public/LandingPage.vue` — single 330-line file with all copy,
  five sections, three of them three-card grids; footer is one line.
- `frontend/tests/views/sentinel-copy.test.ts` — already checks English copy for
  semicolons, AI claims and British spelling; extend it with the banned list.
- Plans list a "Most popular" badge with no data behind it.

## Rejected alternatives

| Option | Why not |
|---|---|
| Customer logo wall | No public customers; inventing one is misleading |
| Animated product walkthrough | Removed in PR #90 at the requester's request |
| Separate security page now | More pages to maintain; one section covers the buyer's first questions |

## Decision log

| Date | Decision |
|---|---|
| 2026-12-11 | The landing page names OpenTelemetry in the fact strip, the integrations list and the connection FAQ (five mentions in the file, both languages). This widens the limit from spec `setup-simplification` for the landing page only; the dashboard rule is unchanged. |
| 2026-12-11 | Security items carry an `id`; `tests/views/landing-page.test.ts` maps each id to the document that states it. |
| 2026-12-11 | Eyebrow labels and capability labels removed; colour tints extended to the connect, security, integrations, plans and closing sections (requester review). |
| 2026-12-11 | English hero and capability screenshots show the Turkish dashboard. English captures are a follow-up if the English page is used for sales. |
