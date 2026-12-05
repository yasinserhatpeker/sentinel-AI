---
slug: toast-notifications
title: One toast system for action results across the application
author: Yasin Serhat Peker
area: frontend
status: active
verification: full
created: 2026-12-05 20:26
updated: 2026-12-05 20:37
branches: feature/toast-notifications
---

# One toast system for action results across the application

## Problem

Action results are shown in many different ways: a bottom-centre `UndoToast` on the
incidents page, a screen-reader-only notice in the project menu, inline green or red lines
on Kurulum, the experiments page and the contact page. After renaming or resetting a
project the user sees nothing at all. The user asked on 2026-12-05 for app-wide toast
notifications that look like the supplied reference: a card at the top right with a
coloured icon, the message, a close button and a thin timer bar at the bottom.

## Scope

**In:**

- **Look.** Fixed at the top right, 16 px from the edges, at most 420 px wide. Rounded card
  with a 1 px border and a soft shadow. A circled icon and text in the variant colour, a
  close "×" on the right and a 3 px timer bar along the bottom edge. Variants: `error`
  (red, light red background as in the reference), `success` (green), `info` (blue). Light
  and dark theme tokens. Mobile: full width minus 16 px margins.
- **Behaviour.** Enter by sliding in from the right, leave by fading. Default duration 5 s
  for success and info, 8 s for errors. Hovering or focusing a toast pauses its timer. At
  most three toasts, newest on top. The same message twice in a row is not stacked.
  Optional action button (used for "Geri al").
- **Accessibility.** Success and info in a polite live region, errors in an assertive one.
  The close button has an accessible name. Toasts never take focus. Reduced motion removes
  the slide and the timer animation, but the timeout still applies.
- **API.** A Pinia store `useToastStore` with `show({ variant, message, action?,
  durationMs? })`, `dismiss(id)` and shortcuts `success`, `error`, `info`. `ToastHost.vue`
  is mounted once in `App.vue`.
- **Migrated messages** (action results, which are short-lived by nature):
  - Incidents: status changes with "Geri al" (replaces `UndoToast`), analysis requested,
    analysis failed to start.
  - Project menu: project created, renamed, reset, and create or rename failures that are
    not field errors.
  - Kurulum: key revoked, key create or revoke failures, copy failures.
  - Experiments: experiment started, stopped, repeated, and start failures.
  - Contact page: "E-posta uygulamanız açıldı" and the send error.
  - Session: the "oturum süresi doldu" style redirect message, if one exists.
  - Login: the failed sign-in message.

**Out:**

- Field validation and form errors next to their fields (project name, signup fields):
  they stay inline, because they belong to the field.
- Persistent states: load failures, empty states, the plan limit banner on Kurulum, the
  issued key panel (the key must stay visible until copied), the live detection notice.
- Browser or push notifications.

**Existing behaviour preserved:**

- The login screen is otherwise unchanged. Only its error message moves to a toast (approved
  exception to the standing rule, 2026-12-05).
- Undo on incident status changes keeps working with the same timing.
- Copy rules: no semicolons, no question headings, the owl is "Sentinel".

## Acceptance criteria

- [ ] Store shows, stacks at most three, removes duplicates, dismisses and times out with pause on hover → `auto:test`
- [ ] Error toasts use an assertive region and the others a polite one → `auto:test`
- [ ] Undo on incident status works through the toast action → `auto:test`
- [ ] `UndoToast.vue` and the screen-reader-only project notice are removed → `auto:check`
- [ ] Suites, type check and build pass → `auto:check`
- [ ] Toast matches the reference in light and dark themes, desktop and mobile → `manual:ui`
- [ ] Each migrated message appears as a toast once per action → `manual:ui`
- [ ] A failed sign-in shows one error toast and the login layout is otherwise unchanged → `manual:ui`

## Affected areas

| Area | Planned change |
|---|---|
| `frontend/src/stores/toast.ts` | new store |
| `frontend/src/components/shared/ToastHost.vue` | new host and toast card |
| `frontend/src/App.vue` | mount the host |
| `frontend/src/views/IncidentsView.vue`, `UndoToast.vue` | move undo to the toast, delete the old component |
| `ProjectMenu.vue`, `SetupView.vue`, `ExperimentsView.vue`, `ContactPage.vue` | call the store instead of inline result lines |
| `frontend/src/assets/base.css` | toast colour tokens for both themes |

## Resolved questions (approved 2026-12-05)

1. **Login error.** The user allowed this one change to the login screen: a failed sign-in
   shows the error as a toast instead of the inline line. Nothing else on the login screen
   changes.
2. **Undo position.** "Geri al" moves to the top-right toast with the others.
3. **Durations.** 5 s for success and info, 8 s for errors.
