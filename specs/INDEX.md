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
| research-system-design | Research, requirements analysis and system design | Yasin Serhat Peker | platform | active | 11/10/2026 17:05 | specs/research-system-design/ |
| demo-telemetry-foundation | Demo telemetry foundation | Yasin Serhat Peker | platform | active | 18/10/2026 16:22 | specs/demo-telemetry-foundation/ |
| ci-pipeline | Local runtime CI pipeline | Yasin Serhat Peker | ci | active | 18/10/2026 17:03 | specs/ci-pipeline/ |
| dashboard-foundation | Local telemetry dashboard foundation | Yasin Serhat Peker | frontend | active | 27/10/2026 14:10 | specs/dashboard-foundation/ |
| telemetry-ingestion | Telemetry ingestion and minute aggregation | Yasin Serhat Peker | telemetry | done | 18/10/2026 17:48 | specs/archive/2026-10-18-telemetry-ingestion/ |
| auth-super-admin-login | Local super-admin JWT authentication | Yasin Serhat Peker | backend | active | 27/10/2026 15:35 | specs/auth-super-admin-login/ |
| demo-microservices | Local demo microservice topology | Yasin Serhat Peker | platform | active | 27/10/2026 14:39 | specs/demo-microservices/ |
| service-dependency-workflow | Order-driven service dependency workflow | Yasin Serhat Peker | platform | active | 27/10/2026 15:45 | specs/service-dependency-workflow/ |
| system-overview | System overview dashboard | Yasin Serhat Peker | frontend | done | 27/10/2026 19:52 | specs/archive/2026-10-27-system-overview/ |
| telemetry-retention-features | Telemetry retention and ML feature pipeline | Yasin Serhat Peker | telemetry | done | 27/10/2026 19:58 | specs/archive/2026-10-27-telemetry-retention-features/ |
| anomaly-detection-fault-experiments | Anomaly detection and fault injection experiments | Yasin Serhat Peker | ml | done | 17/11/2026 16:31 | specs/archive/2026-11-17-anomaly-detection-fault-experiments/ |
| anomaly-hardening-real-data-readiness | Anomaly hardening and real-data model readiness | Yasin Serhat Peker | ml | active | 17/11/2026 17:00 | specs/anomaly-hardening-real-data-readiness/ |
| incident-correlation-root-cause | Incident correlation and AI assisted root cause analysis | Yasin Serhat Peker | platform | active | 26/11/2026 15:34 | specs/incident-correlation-root-cause/ |
| isolation-forest-external-validation | Isolation Forest external validation and advisory analysis | Yasin Serhat Peker | ml | active | 26/11/2026 16:12 | specs/isolation-forest-external-validation/ |
| reliable-observability-model-review | Reliable observability and model review | Yasin Serhat Peker | platform | active | 28/11/2026 09:47 | specs/reliable-observability-model-review/ |
| operator-incident-access | Operator access and cross-service incident view | Yasin Serhat Peker | platform | active | 28/11/2026 16:02 | specs/operator-incident-access/ |
| public-landing-page | Public product landing page | Yasin Serhat Peker | frontend | active | 29/11/2026 20:20 | specs/public-landing-page/ |
| eight-distinct-faults-and-terminal-scores | Eight distinct local faults and terminal detector scores | Yasin Serhat Peker | ml | active | 02/12/2026 10:56 | specs/eight-distinct-faults-and-terminal-scores/ |
| dashboard-redesign | Dashboard UI/UX redesign | Yasin Serhat Peker | platform | active | 04/12/2026 17:31 | specs/dashboard-redesign/ |
| llm-evidence-limits | State LLM output limits to the provider | Yasin Serhat Peker | backend | active | 04/12/2026 18:21 | specs/llm-evidence-limits/ |
| llm-provider-retry | Retry busy LLM providers from the task queue | Yasin Serhat Peker | backend | active | 04/12/2026 18:39 | specs/llm-provider-retry/ |
| dashboard-sentinel-design | Apply the Sentinel design canvas to the dashboard | Yasin Serhat Peker | frontend | active | 04/12/2026 21:45 | specs/dashboard-sentinel-design/ |
| dashboard-home-and-tour | Dashboard home page and first-visit tour | Yasin Serhat Peker | frontend | active | 04/12/2026 21:52 | specs/dashboard-home-and-tour/ |
| dashboard-top-bar | Dashboard top bar with greeting, account and settings | Yasin Serhat Peker | frontend | active | 04/12/2026 21:57 | specs/dashboard-top-bar/ |
| otlp-ingestion | Receive telemetry over OTLP without code changes in the monitored service | Yasin Serhat Peker | telemetry | active | 04/12/2026 22:18 | specs/otlp-ingestion/ |
| auth-transition-and-skeletons | Sign-in and sign-out loading screen, and skeletons for slow views | Yasin Serhat Peker | frontend | active | 04/12/2026 22:58 | specs/auth-transition-and-skeletons/ |
| dashboard-dark-theme | Dark theme toggle for the dashboard | Yasin Serhat Peker | frontend | active | 04/12/2026 23:12 | specs/dashboard-dark-theme/ |
| otlp-runtime-signals | Complete CPU, memory, database and task-failure signals on the OTLP path | Yasin Serhat Peker | telemetry | active | 05/12/2026 09:19 | specs/otlp-runtime-signals/ |
