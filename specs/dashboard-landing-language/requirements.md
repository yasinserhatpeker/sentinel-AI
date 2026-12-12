---
slug: dashboard-landing-language
title: A dashboard that speaks the same visual language as the landing page
author: Yasin Serhat Peker
area: frontend
status: active
verification: full
created: 2026-12-12 15:40
updated: 2026-12-12 16:10
branches: core-development
---

# A dashboard that speaks the same visual language as the landing page

## Problem

The landing page and the dashboard now look like two products. The landing page uses large,
light headings, white space, hairline rules instead of boxes, Plex Mono for numbers and one
signal orange that means "outside normal". The dashboard, seen in the 12 Dec screenshots, still
uses the older vocabulary:

- Every block sits in a bordered, rounded card, and cards nest inside cards (the finding and
  its suggested checks).
- Page heads are a label ("Genel durum") with a subtitle, while the landing page leads with
  a sentence that says what is happening.
- The response-time chart draws five services in five colours, so the one that deviates
  does not stand out.
- Status pills, segmented pill tabs, numbered circles in suggested checks and a checkbox
  on every row add chrome that the landing page has removed as AI-slop patterns.
- The notification list shows a green "Kritik" tag on resolved incidents, which mixes the
  severity with the outcome.

A visitor who signs up after the landing page should recognise the product they were shown.

## Scope

In scope: the dashboard shell (sidebar, top bar), the overview, incidents, incident detail,
service detail and notifications pages, the shared dashboard styles and copy.

Out of scope: new API fields or endpoints, the range comparison of `interactive-overview`
(it builds on this spec), landing page changes, settings and team pages beyond shared styles.

## Acceptance criteria

1. **AC1 — Sentence heads.** The overview, incident detail and service detail pages open with
   a sentence that states the current state in plain words. On the overview, a deviating
   service's name is the only orange text. When nothing deviates, the sentence says so with no
   orange.
2. **AC2 — Orange means outside normal.** Signal orange (`--color-brand`) is used only for a
   service, line, figure or time span that is outside its normal. Charts draw normal services
   in neutral greys and deviating services in orange. Critical severity keeps the danger colour.
3. **AC3 — Rules instead of boxes.** Page sections are separated by hairline rules and space.
   No card sits inside another card. Lists are ruled rows without an outer box.
4. **AC4 — Less chrome.** Status and severity read as text with a small dot. Suggested checks
   are a plain list without numbered circles. Row checkboxes appear only after the user
   chooses to select rows.
5. **AC5 — The incident tells one story.** The incident detail is ordered under the same three
   headings the landing page uses: Deviation, Incident, First step.
6. **AC6 — Honest notification tags.** A notification row shows the event ("opened",
   "resolved") and the severity as separate words. A resolved event is never drawn in the
   danger colour, and a severity is never drawn in the success colour.
7. **AC7 — Both themes and both languages.** Every changed page reads correctly in light and
   dark themes and in Turkish and English. Copy passes the existing copy guards.
8. **AC8 — Checks.** Type check, unit tests and a manual look at each changed page in both
   themes pass. The landing screenshots are recaptured after the change.
