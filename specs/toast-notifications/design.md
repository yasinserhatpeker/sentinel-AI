---
slug: toast-notifications
title: One toast system for action results across the application
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-12-05 20:26
updated: 2026-12-05 20:37
---

# Design — One toast system for action results across the application

## Approach

1. **Store.** `useToastStore` holds `items: Toast[]` (`id`, `variant`, `message`,
   `action?: { label, run }`, `durationMs`, `remainingMs`, `startedAt`). `show` drops an
   identical message already on top, prepends, trims to three, and starts a timer.
   `pause(id)` and `resume(id)` keep the remaining time. Timers are cleared on dismiss.
2. **Host.** `ToastHost.vue` renders two regions: `role="status" aria-live="polite"` for
   success and info, `role="alert" aria-live="assertive"` for errors, stacked in one
   column with `TransitionGroup`. Each card has an inline SVG icon (circle with "!", check
   or "i"), the text, the optional action button, a close button labelled "Bildirimi
   kapat" and the timer bar driven by a CSS animation whose `animation-play-state` follows
   pause.
3. **Tokens.** `--toast-error-bg`, `--toast-error-ink`, `--toast-error-line` and the same
   for success and info, defined for light and dark in `base.css`. The light error colours
   follow the reference: background close to `#fdf2f2`, text and icon close to `#b42318`,
   timer bar the same red.
4. **Migration.** Each listed view replaces its result line or local message ref with a
   store call. Incident undo passes `action: { label: "Geri al", run: undo }` and the
   existing undo window as the duration.
5. **Clean-up.** Delete `UndoToast.vue` and the `notice` ref in `ProjectMenu.vue`.

## Blocking decisions

### Data ownership and retention

- Status: `not_applicable: interface only, no data stored`

### Authentication and query visibility

- Status: `not_applicable: no API change`

### Mutation, audit and logging

- Status: `not_applicable: toasts report results of existing actions`

### Telemetry contract and privacy

- Status: `confirmed`
- Toast text never contains tokens, keys or email addresses. The issued key stays in its
  own panel.

### Operational safety

- Status: `not_applicable: no backend or deployment change`

## Probe findings

- `frontend/src/components/dashboard/UndoToast.vue` — the only toast, bottom centre, dark,
  with a timer bar, used by `IncidentsView.vue`.
- `ProjectMenu.vue:130` — result notices are screen-reader-only.
- `SetupView.vue:145`, `ExperimentsView.vue:116`, `ContactPage.vue` — inline result and
  error lines mixed with persistent states.
- `LoginView.vue:56` — inline login error, frozen by the standing rule.

## Decision log
- 2026-12-05 — Errors sit in their own assertive region above the polite one, so an error
  stays on top even when a success toast arrives later.
- 2026-12-05 — "Analiz başladı" is not a toast: the incident panel already shows the
  pending state. Only a failed request is a toast.
- 2026-12-05 — Creating a project reloads the page, so its toast is stored once in
  `sessionStorage` and shown when the next page starts.
- 2026-12-05 — Sign-in failures say "Kullanıcı adı veya parola hatalı." for
  `invalid_credentials` and keep the general message for other failures. The signup
  form keeps its inline error next to the form.
