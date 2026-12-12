# Spec Index

**Append-only — do not reformat this file.** Add a row when a spec is created and update
the same row when its status changes. Do not move existing rows. Use the index rules in
[`README.md`](./README.md) for repairs.

**Columns:** `slug` identity · `title` · requesting human `author` · `area` · `status`
(`draft` / `active` / `done`) · `updated` (`DD/MM/YYYY HH:mm`) · `location`.

**Identity** is the slug: active specs live at `specs/<slug>/`, archived ones at
`specs/archive/<YYYY-MM-DD>-<slug>/`.

| slug | title | author | area | status | updated | location |
| --- | --- | --- | --- | --- | --- | --- |
| research-system-design | Research, requirements analysis and system design | Yasin Serhat Peker | platform | done | 11/10/2026 17:05 | specs/archive/2026-10-11-research-system-design/ |
| demo-telemetry-foundation | Demo telemetry foundation | Yasin Serhat Peker | platform | done | 18/10/2026 16:22 | specs/archive/2026-10-18-demo-telemetry-foundation/ |
| ci-pipeline | Local runtime CI pipeline | Yasin Serhat Peker | ci | done | 18/10/2026 17:03 | specs/archive/2026-10-18-ci-pipeline/ |
| dashboard-foundation | Local telemetry dashboard foundation | Yasin Serhat Peker | frontend | done | 27/10/2026 14:10 | specs/archive/2026-10-27-dashboard-foundation/ |
| telemetry-ingestion | Telemetry ingestion and minute aggregation | Yasin Serhat Peker | telemetry | done | 18/10/2026 17:48 | specs/archive/2026-10-18-telemetry-ingestion/ |
| auth-super-admin-login | Local super-admin JWT authentication | Yasin Serhat Peker | backend | done | 27/10/2026 15:35 | specs/archive/2026-10-27-auth-super-admin-login/ |
| demo-microservices | Local demo microservice topology | Yasin Serhat Peker | platform | done | 27/10/2026 14:39 | specs/archive/2026-10-27-demo-microservices/ |
| service-dependency-workflow | Order-driven service dependency workflow | Yasin Serhat Peker | platform | done | 27/10/2026 15:45 | specs/archive/2026-10-27-service-dependency-workflow/ |
| system-overview | System overview dashboard | Yasin Serhat Peker | frontend | done | 27/10/2026 19:52 | specs/archive/2026-10-27-system-overview/ |
| telemetry-retention-features | Telemetry retention and ML feature pipeline | Yasin Serhat Peker | telemetry | done | 27/10/2026 19:58 | specs/archive/2026-10-27-telemetry-retention-features/ |
| anomaly-detection-fault-experiments | Anomaly detection and fault injection experiments | Yasin Serhat Peker | ml | done | 17/11/2026 16:31 | specs/archive/2026-11-17-anomaly-detection-fault-experiments/ |
| anomaly-hardening-real-data-readiness | Anomaly hardening and real-data model readiness | Yasin Serhat Peker | ml | done | 17/11/2026 17:00 | specs/archive/2026-11-17-anomaly-hardening-real-data-readiness/ |
| incident-correlation-root-cause | Incident correlation and AI assisted root cause analysis | Yasin Serhat Peker | platform | done | 26/11/2026 15:34 | specs/archive/2026-11-26-incident-correlation-root-cause/ |
| isolation-forest-external-validation | Isolation Forest external validation and advisory analysis | Yasin Serhat Peker | ml | done | 26/11/2026 16:12 | specs/archive/2026-11-26-isolation-forest-external-validation/ |
| reliable-observability-model-review | Reliable observability and model review | Yasin Serhat Peker | platform | done | 28/11/2026 09:43 | specs/archive/2026-11-28-reliable-observability-model-review/ |
| operator-incident-access | Operator access and cross-service incident view | Yasin Serhat Peker | platform | done | 28/11/2026 16:02 | specs/archive/2026-11-28-operator-incident-access/ |
| public-landing-page | Public product landing page | Yasin Serhat Peker | frontend | done | 29/11/2026 20:20 | specs/archive/2026-11-29-public-landing-page/ |
| eight-distinct-faults-and-terminal-scores | Eight distinct local faults and terminal detector scores | Yasin Serhat Peker | ml | done | 02/12/2026 10:56 | specs/archive/2026-12-02-eight-distinct-faults-and-terminal-scores/ |
| dashboard-redesign | Dashboard UI/UX redesign | Yasin Serhat Peker | platform | done | 04/12/2026 17:31 | specs/archive/2026-12-04-dashboard-redesign/ |
| llm-evidence-limits | State LLM output limits to the provider | Yasin Serhat Peker | backend | done | 04/12/2026 18:21 | specs/archive/2026-12-04-llm-evidence-limits/ |
| llm-provider-retry | Retry busy LLM providers from the task queue | Yasin Serhat Peker | backend | done | 04/12/2026 18:39 | specs/archive/2026-12-04-llm-provider-retry/ |
| dashboard-sentinel-design | Apply the Sentinel design canvas to the dashboard | Yasin Serhat Peker | frontend | done | 04/12/2026 21:45 | specs/archive/2026-12-04-dashboard-sentinel-design/ |
| dashboard-home-and-tour | Dashboard home page and first-visit tour | Yasin Serhat Peker | frontend | done | 04/12/2026 21:52 | specs/archive/2026-12-04-dashboard-home-and-tour/ |
| dashboard-top-bar | Dashboard top bar with greeting, account and settings | Yasin Serhat Peker | frontend | done | 04/12/2026 21:57 | specs/archive/2026-12-04-dashboard-top-bar/ |
| otlp-ingestion | Receive telemetry over OTLP without code changes in the monitored service | Yasin Serhat Peker | telemetry | done | 04/12/2026 22:18 | specs/archive/2026-12-04-otlp-ingestion/ |
| auth-transition-and-skeletons | Sign-in and sign-out loading screen, and skeletons for slow views | Yasin Serhat Peker | frontend | done | 04/12/2026 22:58 | specs/archive/2026-12-04-auth-transition-and-skeletons/ |
| dashboard-dark-theme | Dark theme toggle for the dashboard | Yasin Serhat Peker | frontend | done | 04/12/2026 23:12 | specs/archive/2026-12-04-dashboard-dark-theme/ |
| otlp-runtime-signals | Complete CPU, memory, database and task-failure signals on the OTLP path | Yasin Serhat Peker | telemetry | done | 09/12/2026 10:35 | specs/archive/2026-12-09-otlp-runtime-signals/ |
| codebase-cleanup | Clean up and reorganise the repository so a reader can follow it | Yasin Serhat Peker | platform | done | 05/12/2026 09:56 | specs/archive/2026-12-05-codebase-cleanup/ |
| external-holdout-validation | Independent external validation of the Isolation Forest method on unseen RCAEval and PetShop data | Yasin Serhat Peker | ml | done | 05/12/2026 11:23 | specs/archive/2026-12-05-external-holdout-validation/ |
| incident-noise-reduction | Fewer false incidents through active-model precedence, two-window confirmation and automatic resolution | Yasin Serhat Peker | backend | done | 09/12/2026 11:10 | specs/archive/2026-12-09-incident-noise-reduction/ |
| presentation-ux-improvements | Plain incident suggestions, a calmer incident list, live detection notice, spread diagram, accessibility and yesterday comparison | Yasin Serhat Peker | frontend | active | 05/12/2026 14:35 | specs/presentation-ux-improvements/ |
| saas-workspaces-signup | Workspaces, self-service signup, per-workspace ingestion keys and a three-service free tier | Yasin Serhat Peker | backend | done | 09/12/2026 11:10 | specs/archive/2026-12-09-saas-workspaces-signup/ |
| multi-project-workspaces | Several projects per account with a project menu, renaming and project reset | Yasin Serhat Peker | backend | done | 09/12/2026 10:35 | specs/archive/2026-12-09-multi-project-workspaces/ |
| deployment-events | Deployment events recorded at release time and linked into incident context and timeline | Yasin Serhat Peker | backend | done | 09/12/2026 10:35 | specs/archive/2026-12-09-deployment-events/ |
| plan-project-limits | Plans differ by project count only, an upgrade path at the limit and plan cards without prices | Yasin Serhat Peker | backend | done | 09/12/2026 11:10 | specs/archive/2026-12-09-plan-project-limits/ |
| toast-notifications | One toast system for action results across the application | Yasin Serhat Peker | frontend | active | 05/12/2026 20:37 | specs/toast-notifications/ |
| setup-simplification | A guided Kurulum page that connects services in a few steps, in plain language | Yasin Serhat Peker | frontend | done | 09/12/2026 10:35 | specs/archive/2026-12-09-setup-simplification/ |
| dashboard-language | Natural English across the application and a language choice in the dashboard | Yasin Serhat Peker | frontend | done | 06/12/2026 09:31 | specs/archive/2026-12-06-dashboard-language/ |
| analysis-language | Incident suggestions in the reader's language | Yasin Serhat Peker | backend | done | 06/12/2026 10:40 | specs/archive/2026-12-06-analysis-language/ |
| ci-cd-pipeline | A working CI pipeline for core-development and main | Yasin Serhat Peker | ci | done | 06/12/2026 11:30 | specs/archive/2026-12-06-ci-cd-pipeline/ |
| ui-ux-audit | Fix the navigation, interaction and consistency issues found in the dashboard audit | Yasin Serhat Peker | frontend | done | 09/12/2026 10:35 | specs/archive/2026-12-09-ui-ux-audit/ |
| memory-pressure-detection | Detect memory pressure that the Isolation Forest models miss | Yasin Serhat Peker | ml | active | 09/12/2026 13:48 | specs/memory-pressure-detection/ |
| fault-separation-analysis-accuracy | One incident per fault, working queue and CPU signals, and measured root-cause accuracy | Yasin Serhat Peker | ml | active | 11/12/2026 10:08 | specs/fault-separation-analysis-accuracy/ |
| repository-layout-cleanup | A clean, domain-grouped folder layout with unchanged behaviour | Yasin Serhat Peker | platform | done | 10/12/2026 19:40 | specs/archive/2026-12-10-repository-layout-cleanup/ |
| app-label-rename | Rename the Django app from demo to sentinel, tables and history included | Yasin Serhat Peker | platform | done | 10/12/2026 18:40 | specs/archive/2026-12-10-app-label-rename/ |
| serializers-and-readme | Split the API serializers by area and point the README at the detailed docs | Yasin Serhat Peker | platform | done | 10/12/2026 20:15 | specs/archive/2026-12-10-serializers-and-readme/ |
| final-evaluation | Reproducible final evaluation of detection, incident separation and root-cause findings | Yasin Serhat Peker | ml | active | 11/12/2026 10:40 | specs/final-evaluation/ |
| enterprise-readiness | Enterprise readiness roadmap: SSO, roles and audit, notifications, real systems, deployment, reliability and compliance | Yasin Serhat Peker | platform | active | 11/12/2026 14:00 | specs/enterprise-readiness/ |
| workspace-roles-and-audit | Workspace roles (owner, admin, operator, viewer), member management and an audit trail | Yasin Serhat Peker | platform | active | 11/12/2026 14:40 | specs/workspace-roles-and-audit/ |
| demo-services-decoupling | Move the demo microservices out of the product and connect them through public contracts | Yasin Serhat Peker | platform | active | 11/12/2026 13:10 | specs/demo-services-decoupling/ |
| incident-notifications | Incident notifications: in-app inbox, Slack and Microsoft Teams, and a settings page | Yasin Serhat Peker | backend | active | 11/12/2026 17:40 | specs/incident-notifications/ |
| oidc-single-sign-on | Single sign-on with OpenID Connect | Yasin Serhat Peker | backend | active | 11/12/2026 18:40 | specs/oidc-single-sign-on/ |
| landing-enterprise-redesign | An enterprise landing page with concrete copy, real product views and a security section | Yasin Serhat Peker | frontend | active | 11/12/2026 16:52 | specs/landing-enterprise-redesign/ |
| dashboard-ui-refresh | An enterprise-grade refresh of the signed-in dashboard in the landing page's visual language | Yasin Serhat Peker | frontend | active | 11/12/2026 20:20 | specs/dashboard-ui-refresh/ |
| dashboard-saved-views-and-ownership | Saved incident views, incident owner and a profile page | Yasin Serhat Peker | backend | active | 12/12/2026 10:30 | specs/dashboard-saved-views-and-ownership/ |
| incident-signal-consistency | One status across screens and incident evidence that matches its finding | Yasin Serhat Peker | platform | active | 12/12/2026 14:10 | specs/incident-signal-consistency/ |
| observability-gaps-plan | Closing the gaps an observability buyer asks about, starting with alert rules and paging | Yasin Serhat Peker | platform | active | 12/12/2026 12:40 | specs/observability-gaps-plan/ |
| interactive-overview | An overview that narrows as you select and compares a chosen range with normal | Yasin Serhat Peker | frontend | draft | 12/12/2026 15:05 | specs/interactive-overview/ |
| dashboard-landing-language | A dashboard that speaks the same visual language as the landing page | Yasin Serhat Peker | frontend | active | 12/12/2026 16:10 | specs/dashboard-landing-language/ |
| incident-page-evidence | Incident page evidence - what changed before, what is different, what happened | Yasin Serhat Peker | platform | active | 12/12/2026 16:45 | specs/incident-page-evidence/ |
