---
slug: plan-project-limits
title: Plans differ by project count only, an upgrade path at the limit and plan cards without prices
author: Yasin Serhat Peker
area: backend
status: active
created: 2026-12-05 20:26
updated: 2026-12-05 20:50
---

# Tasks — Plans differ by project count only, an upgrade path at the limit and plan cards without prices

## Phase 0 — Probe and gates

- [x] Read the create view, plan constants, project menu and landing plan cards.
- [x] Confirm the blocking decisions in `design.md` (approved 2026-12-05).
- [x] Resolve open questions 1–3 (approved 2026-12-05).
- [x] Record verification baselines (backend 244 tests, frontend 111 tests and build).

## Phase 1 — Implement

- [x] Plan constants, account plan and summary.
- [x] Create with the per-plan limit and the account plan, new error code.
- [x] `account` block in the list response.
- [x] `set_account_plan` command.
- [x] Backend tests.
- [x] Store, messages and the project menu limit dialog.
- [x] Landing cards and FAQ without prices, Turkish and English.
- [x] Remove the service limit from ingestion, the API usage and the interface.
- [x] Landing, FAQ and signup copy without service counts.
- [x] Rename any owned project from the menu list without switching to it; drop the environment name from the menu and the Kurulum service list.
- [x] Menu trigger titled "Projeler", the limit offer as the menu item, Kurulum upgrade link, no open-incident count in the side navigation, no initial badges in the project menu.
- [x] A "Yeni proje" button beside the menu trigger; at the limit it opens the limit dialog (seen on the free test account: "Proje sınırına ulaştınız" with "Premium'a yükseltin"), icon-only under 720px.
- [x] Rebuild and run the manual checks.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Free, premium, enterprise limits and new project plan | `auto:test` | `test_free_account_opens_one_project`, `test_premium_account_opens_five_projects_and_new_ones_are_premium`, `test_enterprise_account_has_no_project_limit`, `test_superuser_creates_without_a_limit` pass, 2026-12-05 |
| Account block in the list | `auto:test` | The same tests read `account` (plan, count, limit; operator projects not counted), 2026-12-05 |
| `set_account_plan` | `auto:test` | `test_account_plan_command_changes_every_owned_project_only` passes (owned projects only, no email in the output, unknown account refused), 2026-12-05 |
| Limit messages and landing without prices | `auto:test` | `plan.test.ts` project limit tests and `sentinel-copy.test.ts` "landing plans" pass, 2026-12-05 |
| No service limit | `auto:test` | `test_free_plan_accepts_any_number_of_services` (7 services through OTLP, evidence and deployments on a free project; `service_limit` null) and `plan.test.ts` "counts services without a limit" pass; the copy test refuses "servise kadar", "three services", 2026-12-05 |
| Suites and build | `auto:check` | After the service-limit removal: backend 247 tests OK; frontend 123 passed; `vue-tsc` clean; `vite build` OK, 2026-12-05. No model change, no migration |
| Live API | `manual:api` | Against the rebuilt stack: the premium test account reads `{plan: premium, project_count: 2, project_limit: 5}`; a temporary free account (rolled back, nothing stored) reads `free 1 / 1` and gets 409 `project_limit_reached` for a second project; the superuser reads `enterprise`, no limit, 2026-12-05 |
| Kurulum and rename from the list | `manual:ui` | Kurulum reads "5 servis izleniyor" with the no-limit note, no meter, no "local"; the menu detail reads "5 servis"; the pencil next to "Blog Servisi" opened the dialog with its name, saved and showed "Proje adı güncellendi." while the demo stayed selected; the demo row has no pencil, 2026-12-05 |
| Premium at the limit | `manual:ui` | 2026-12-09 10:39, a temporary premium account with five owned projects (random password never shown, deleted after the check) in a separate `127.0.0.1:5174` tab: "Yeni proje" opens "Proje sınırına ulaştınız" with "Premium planda beş proje açabilirsiniz. Daha fazlası için ekibimizle görüşün." and the "Ekibimizle görüşün" button; no "Premium'a yükseltin" in its top bar |
| Top bar for the superuser | `manual:ui` | No "Premium'a yükseltin" in the superuser's top bar, "Yeni proje" without a usage line, 2026-12-05 |
| Landing and signup signed out | `manual:ui` | In a tab on `127.0.0.1:5174` (separate storage, the operator stays signed in): cards read "1 proje", "5 proje", "Proje sayısına göre fiyatlandırma", "Sınırsız servis" with no price; the FAQ has no service question; signup reads "Bir projeyle ücretsiz başlayın." and its repeated enterprise sentence was removed, 2026-12-05 |
| Free owner | `manual:ui` | A free test account (`ucretsiz-kontrol@example.test`, random password never shown) sees "Premium'a yükseltin" in the top bar; the menu reads "Projeler / Kontrol Projesi" and offers "Premium'a yükseltin · 1 / 1 proje" instead of "Yeni proje", which opens `/contact?interest=monitoring` with "Servis izleme" selected, 2026-12-05 |
| No open-incident count | `auto:test` | `overview-view.test.ts` "keep the side navigation free of an open-incident count" passes; the sidebar shows "Olaylar" alone, 2026-12-05 |

- [x] Record every automatic command result.
- [x] Confirm the commit trailer uses `Spec: plan-project-limits`.
