---
slug: multi-project-workspaces
title: Several projects per account with a project menu, renaming and project reset
author: Yasin Serhat Peker
area: backend
status: active
created: 2026-12-05 17:57
updated: 2026-12-05 19:19
---

# Tasks — Several projects per account with a project menu, renaming and project reset

## Phase 0 — Probe and gates

- [x] Read workspace model, resolution, views, signup, backfill and the top bar.
- [x] Record all blocking decisions in `design.md`.
- [x] Resolve open questions 1–3 (approved 2026-12-05).
- [x] Record verification baselines (backend 226 tests, frontend 108 tests and build).

## Phase 1 — Implement

- [x] Membership foreign key and unique pair; note the migration for local generation.
- [x] Header-based selection and per-project role.
- [x] Project list for members, create with the free-project limit, rename, reset.
- [x] Signup and `assign_demo_workspace` with several memberships.
- [x] Backend tests.
- [x] `ProjectMenu.vue`, store and service changes, dialogs, "proje" wording.
- [x] Take a database dump, rebuild, check existing accounts and the superuser flow.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Selection, foreign slug 404, first project by default | `auto:test` | `test_projects` and `test_member_cannot_select_a_workspace_they_do_not_belong_to` pass, 2026-12-05 |
| Per-project role | `auto:test` | `test_role_comes_from_the_selected_project` passes, 2026-12-05 |
| Project list | `auto:test` | `test_list_holds_the_callers_projects_with_roles` and the superuser list test pass, 2026-12-05 |
| Create and free-project limit | `auto:test` | `test_create_respects_one_free_project_and_ignores_premium`, `test_superuser_creates_without_a_limit` pass, 2026-12-05 |
| Rename | `auto:test` | `test_owner_renames_and_the_slug_stays` passes, 2026-12-05 |
| Reset | `auto:test` | `test_reset_revokes_keys_clears_services_and_keeps_data` passes, 2026-12-05 |
| Signup and backfill | `auto:test` | Signup tests and `test_demo_backfill_keeps_members_of_other_projects_out_of_the_demo` pass, 2026-12-05 |
| Suites and build | `auto:check` | Backend 234 tests OK; frontend 109 passed; `vue-tsc` clean; `vite build` OK, 2026-12-05. The test settings run without migrations, so the migration check is the live one below |
| Migration | `manual:api` | Dump `sentinel-before-multi-project-20261205-1913.dump` (96 MB, 30 tables) taken first. The API generated `demo.0010_alter_workspacemembership_options_and_more` in the runtime volume and applied it; nothing was written to the source tree, 2026-12-05 |
| Existing data after migration | `manual:api` | Workspaces demo and e2e-deneme, 1 membership, 87 demo incidents unchanged, 2026-12-05 |
| Project menu | `manual:ui` | Superuser sees "Demo ortamı · local · 5 servis", all projects, "Yeni proje" and "Kurulum ve anahtarlar"; rename and reset appear on E2E Deneme and not on the demo; switching works both ways; the new-project dialog validates an empty name and closes with Escape, 2026-12-05. Create, rename and reset were not run on the live data at that point |
| Customer flow | `manual:api` | Test account `proje-deneme@example.test` signed up through the API with a random, unprinted password: first project free and owner; second free project 409 `free_project_limit`; after `set_workspace_plan proje-deneme-magaza premium` a second free project 201; default selection the first project, header selection the second; `demo` and `e2e-deneme` 404; rename kept the slug; reset revoked 1 key, a repeat revoked 0, 2026-12-05 |
| Menu rename and reset | `manual:ui` | As superuser on the test project: rename dialog opens with the name selected and saves "Blog Servisi"; reset confirmation names what is revoked and kept, then opens Kurulum with "veri bekleniyor · 0 / 3 servis"; switched back to the demo, 2026-12-05 |

- [x] Record every automatic command result.
- [x] Confirm the commit trailer uses `Spec: multi-project-workspaces`.
