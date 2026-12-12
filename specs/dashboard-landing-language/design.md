---
slug: dashboard-landing-language
title: A dashboard that speaks the same visual language as the landing page
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-12-12 15:40
updated: 2026-12-12 16:10
---

# Design — A dashboard that speaks the same visual language as the landing page

## What carries over from the landing page

| Landing page | Dashboard |
| --- | --- |
| A headline sentence with one orange phrase | The overview opens with a state sentence. The deviating service's name is orange. |
| Hairline rules between sections, no nested boxes | `dash-panel` loses its border and radius by default. Sections get a top rule and a heading. |
| Plex Mono for figures | Already on the overview figures. Extend to times, durations and chart axes. |
| One accent colour with one meaning | Orange marks values outside normal. Other lines are grey. |
| Plain step headings without numbers | Incident detail sections: Deviation, Incident, First step. |

## Shell

The sidebar stays, because eight destinations and the project switcher do not fit a top bar on
laptop widths. It becomes lighter: the project switcher is a line of text with a chevron, not a
boxed field, and the active item uses a weight change and a short rule instead of a filled
pill. The top bar keeps search, language, theme, settings and the account menu.

## Overview

1. State sentence, about 32px, regular weight, tight tracking, as on the landing hero.
   Examples: "payments-api has been slower than normal since 14:05." or "All five services are
   working normally."
2. The experiment notice moves into the sentence's second line as plain text with a link,
   instead of an amber banner.
3. Figures: four columns divided by hairlines, no outer box, Plex Mono values.
4. Chart: neutral greys for normal services, orange for deviating ones. The legend lists
   deviating services first.

## Incident detail

The drawer is ordered as Deviation (the measurement that left its normal, with the chart),
Incident (which services were grouped, when it started and ended, the owner), First step (the
suggested checks as a plain list). The finding's nested card is removed.

## Lists

Incident and notification rows are ruled rows. Status is a dot and a word. Checkboxes are
hidden until "Select" is chosen in the list header.

## Colour tokens

No new token. `--color-brand` gains a second role ("outside normal") in addition to the logo,
documented in `tokens.css`. The warning amber is kept only for warnings that are not
deviations, such as a running experiment, if it stays a notice.

## Risks

- Orange for deviation and red for critical must stay distinguishable for colour-blind
  readers. Every orange or red mark is paired with a word.
- Removing borders can make dense areas harder to scan. The service table keeps its row rules.
