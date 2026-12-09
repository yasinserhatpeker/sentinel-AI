---
slug: toast-notifications
title: One toast system for action results across the application
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-12-05 20:26
updated: 2026-12-05 20:50
---

# Tasks — One toast system for action results across the application

## Phase 0 — Probe and gates

- [x] Inventory status, alert and live-region messages and the existing toast.
- [x] Confirm the blocking decisions in `design.md` (approved 2026-12-05).
- [x] Resolve open questions 1–3 (approved 2026-12-05).
- [x] Record verification baselines (frontend 113 tests and build).

## Phase 1 — Implement

- [x] Toast store with tests.
- [x] `ToastHost.vue`, tokens for both themes, mount in `App.vue`.
- [x] Incidents undo through the toast, delete `UndoToast.vue`.
- [x] Project menu, Kurulum, experiments and contact messages.
- [x] Manual checks in light, dark and mobile.
- [x] Wrong credentials read "Kullanıcı adı veya parola hatalı.": `auth.ts` throws a plain `Error` whose message is the API code, so `LoginView` reads that message as the code.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Store: stack of three, duplicates, timeouts, pause, action, flash | `auto:test` | `stores/toast.test.ts` 6 tests pass, 2026-12-05 |
| Live regions, single host, old toast removed, login toast | `auto:test` | `components/shared/toast-host.test.ts` 3 tests pass, 2026-12-05 |
| Undo through the toast | `auto:check` | `IncidentsView.vue` passes "Geri al" as the toast action with `UNDO_WINDOW_MS`; type check clean. No DOM test tooling in the project, so the click path is a manual check. 2026-12-09: the live click failed with `TypeError: Illegal invocation` because `holdAction` stored `setTimeout` on an object (broken since 2026-12-04). Fixed on `fix/held-action-timers` with a test that calls the timers the way a browser does. After the fix, on an open incident: "İncelemeye al" shows "Olay incelemeye alındı." with "Geri al"; pressing it shows "Geri alındı, olay açık kaldı.", the button returns, and the server keeps `open` with no timeline event |
| `UndoToast.vue` and the hidden notice removed | `auto:check` | File deleted, no references left (`toast-host.test.ts`), 2026-12-05 |
| Suites and build | `auto:check` | Frontend 123 passed; `vue-tsc` clean; `vite build` OK, 2026-12-05 |
| Look, dark and light | `manual:ui` | Renaming the test project "Blog Servisi" showed "Proje adı güncellendi." top right in the dark theme with its timer bar. A temporary error and success pair drawn in the light theme matches the reference (pink tint, red icon and text, close button, red bar); the theme class was restored and nothing was stored, 2026-12-05 |
| Login error | `manual:ui` | In a signed-out tab on `127.0.0.1:5174` (separate storage, the operator's session untouched) an unknown user with a random password first showed the generic "Giriş yapılamadı…" toast; the API returned 401 `invalid_credentials`. After the fix the toast reads "Kullanıcı adı veya parola hatalı.", 2026-12-05 |
| Mobile, each migrated message | `manual:ui` | 2026-12-09 at 375 px: revoking a temporary Kurulum key shows one success toast "toast-kontrol-gecici iptal edildi." in the polite region, fixed at the top with 16 px side gutters (343 px wide) and no horizontal overflow. Starting an experiment on Deneyler shows one success toast. Project rename was covered on 2026-12-05 and the login error on 2026-12-05. Contact form on a signed-out `127.0.0.1:5174` tab with test data: one error toast "Talep adresi henüz yapılandırılmadı…" in the assertive region, since `VITE_CONTACT_EMAIL` is not set locally |

- [x] Record every automatic command result.
- [x] Confirm the commit trailer uses `Spec: toast-notifications`.
