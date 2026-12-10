# SentinelAI

SentinelAI is an observability and anomaly detection platform for microservices. It
collects HTTP, database, runtime and queue telemetry over OpenTelemetry, builds
five-minute feature windows, detects anomalies with baseline detectors and Isolation
Forest, and groups related anomalies into incidents. For any incident, an operator can
request a root cause suggestion from an external LLM API. The suggestion is advisory and
never triggers an action on its own.

The repository runs as a complete local stack in Docker, including five demo services
that produce real traffic and a controlled fault injection lab.

> **Scope:** this repository is for local development and demonstration. It contains no
> production deployment. Fault injection only targets allowlisted local demo services.

## Contents

- [Features](#features)
- [Architecture](#architecture)
- [Technology](#technology)
- [Getting started](#getting-started)
- [Dashboard](#dashboard)
- [Projects, plans and ingestion keys](#projects-plans-and-ingestion-keys)
- [Telemetry and detection pipeline](#telemetry-and-detection-pipeline)
- [Incidents and root cause suggestions](#incidents-and-root-cause-suggestions)
- [Management commands](#management-commands)
- [Development](#development)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [Continuous integration](#continuous-integration)
- [Documentation](#documentation)

## Features

- **OpenTelemetry ingestion.** Traces and metrics arrive over OTLP, either directly from
  a service SDK or through an OpenTelemetry Collector. Payloads are validated for shape,
  timestamps and size, and malformed data is rejected.
- **Multi-project accounts.** Self-service signup, one or more projects per account,
  per-project ingestion keys and a guided setup page that confirms when the first
  service connects.
- **Anomaly detection.** Static thresholds, a Median-MAD baseline and a per-service
  Isolation Forest score every five-minute window. A newly trained model stays inactive
  until a person activates it.
- **Incident correlation.** Related anomalies across services become one incident with
  a timeline, scoped metrics, technical evidence and nearby releases.
- **Root cause suggestions.** A bounded, redacted incident context is sent to OpenAI or
  Gemini. The answer cites evidence IDs, lists alternative hypotheses and next steps,
  and is written in the reader's language.
- **Release events.** `deployment.v1` records when a service version went live, so
  incidents can show releases that happened just before them.
- **Fault lab.** Eight fault types can be injected into the demo services under real
  traffic to measure detection quality against ground truth.
- **Bilingual dashboard.** Turkish (default) and English, with light and dark themes.

## Architecture

```text
                 Vue 3 dashboard (localhost:5174)
                              │
              Django REST API + JWT (localhost:8000)
                 │                          │
            PostgreSQL              Redis + Celery worker + Celery Beat
   raw event → minute aggregate → features.v2 → detection → incident → suggestion
                 ▲
       OpenTelemetry Collector (4317 gRPC / 4318 HTTP)
                 ▲
   orders-api → payments-api → inventory-api → notifications-api → reporting-worker
```

The demo services send telemetry over OTLP to the Collector, which forwards it to the
authenticated `/api/otlp/` endpoints. Celery Beat builds minute aggregates every minute.
Every five minutes it builds feature windows, scores them and deletes raw events that
have passed the retention period.

### Repository layout

| Path | Contents |
|---|---|
| `backend/` | Django project (`config/`) and the `sentinel` application |
| `backend/sentinel/` (root) | Django and Celery entry points: `apps.py`, `urls.py`, `tasks.py`, `serializers.py` |
| `backend/sentinel/views/` | API endpoints by area: `auth`, `ingestion`, `telemetry`, `overview`, `incidents`, `detection`, `faults`, `workspaces`, `orders`, `health` |
| `backend/sentinel/models/` | Data models: `telemetry`, `detection`, `incidents`, `experiments`, `workspaces`, `orders` |
| `backend/sentinel/auth/` | Dashboard roles, login backend, machine principals for services and the Collector |
| `backend/sentinel/workspaces/` | Tenant scope, request workspace resolution, service registry |
| `backend/sentinel/ingestion/` | OTLP decoding into the `telemetry.v1` contract |
| `backend/sentinel/telemetry_pipeline/` | Raw event storage, minute aggregates, feature windows, data quality, recovery |
| `backend/sentinel/detection/` | Baseline detectors, Isolation Forest, evaluation and model readiness |
| `backend/sentinel/detection/benchmarks/` | Offline external benchmarks (RCAEval, PetShop) and their stored results |
| `backend/sentinel/incidents/` | Incident correlation and root cause analysis |
| `backend/sentinel/faults/` | Fault experiments and ground truth |
| `backend/sentinel/common/` | API exception handler, security headers, the backend's own OpenTelemetry setup |
| `backend/sentinel/management/commands/` | Experiment, evaluation and administration commands (grouped in its `README.md`) |
| `backend/sentinel/tests/` | Tests, one sub-package per area above |
| `frontend/src/views/` | Pages: landing, sign in, sign up, contact and the dashboard screens |
| `frontend/src/components/` | `public/` (landing and contact), `dashboard/`, `shared/` |
| `frontend/src/stores/`, `telemetry/`, `incidents/` | Pinia stores, API clients and screen logic |
| `frontend/src/api/` | Session (sign-in, CSRF, token refresh), the shared request helper, and the active workspace and environment sent with every request |
| `frontend/src/experiments/` | Fault experiments: API client, types, presets, steps, labels and demo activity |
| `frontend/src/onboarding/` | Home greeting, home copy and the guided tour |
| `frontend/tests/` | Vitest tests, in the same folders as the `src/` code they cover |
| `frontend/src/i18n/` | Turkish and English copy and the language switch |
| `demo-services/` | Five independent Django demo services and their workers |
| `telemetry/` | OpenTelemetry Collector configuration |
| `workload/` | Workload runner that sends real order traffic |
| `docs/` | Guides and dated reports, starting at [docs/README.md](docs/README.md) |
| `specs/` | Requirements, design decisions and task lists, with finished work in `specs/archive/` |

## Technology

| Layer | Stack |
|---|---|
| API | Python 3.13, Django 5.2, Django REST Framework, Simple JWT |
| Background work | Celery 5.5 with Redis, Celery Beat |
| Storage | PostgreSQL |
| Telemetry | OpenTelemetry SDK and Collector, OTLP over HTTP and gRPC |
| Detection | scikit-learn (Isolation Forest), statistical baselines |
| Root cause suggestions | External LLM API: OpenAI Responses API or Google Gemini |
| Dashboard | Vue 3, TypeScript, Pinia, Vue Router, Tailwind CSS 4, Vite |
| Tests | Django test runner, unittest, Vitest, vue-tsc |
| Runtime | Docker Compose, GitHub Actions for CI |

## Getting started

### Requirements

- Git
- Docker Desktop, or Docker Engine with the Compose plugin
- At least 6 GB of free memory for Docker
- Free ports `5174`, `8000`, `4317` and `4318`

Python, Node.js, PostgreSQL and Redis do not need to be installed on the host.

### 1. Clone the repository

```bash
git clone https://github.com/yasinserhatpeker/sentinel-AI.git
cd sentinel-AI
```

### 2. Create the local environment file

```bash
cp .env.example .env
```

Replace every placeholder in `.env`. These values are for your machine only and are
never committed. To generate a random value:

```bash
openssl rand -hex 32
```

| Variable | Required | Purpose |
|---|---|---|
| `DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY` | Yes | Django and token signing |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Yes | Main database |
| `SENTINEL_OTLP_INGEST_KEY` | For the demo stack | Lets the local Collector send demo telemetry. When empty, the OTLP path stays closed and the dashboard shows no data |
| `RAW_TELEMETRY_RETENTION_DAYS` | No | Raw event retention, 3 days by default |
| `INCIDENT_LLM_PROVIDER`, `INCIDENT_LLM_MODEL`, `INCIDENT_LLM_API_KEY`, `GEMINI_API_KEY` | No | Root cause suggestions. See [Incidents and root cause suggestions](#incidents-and-root-cause-suggestions) |
| `VITE_CONTACT_EMAIL` | No | Address shown on the contact page |

### 3. Start the stack

```bash
docker compose up -d --build
docker compose ps
```

The first build takes a few minutes. On start, the API generates and applies migrations
inside its own volume. Migration files are not kept in the repository.

### 4. Create an account

Open [http://localhost:5174](http://localhost:5174) and sign up, or create a developer
account from the command line:

```bash
docker compose exec api python manage.py createsuperuser
```

Sign in with a username or email. For end users who should only watch the system, create
an [operator account](docs/guides/operator-access.md) instead of a superuser. Operators
see the monitoring and incident screens but not developer actions such as the fault lab.

### 5. Generate traffic

```bash
docker compose --profile workload up -d --build workload-runner
```

The runner sends bounded, real requests through the order flow. The dashboard only shows
telemetry from these requests and from completed background jobs. See
[docs/detection/model-readiness-workload.md](docs/detection/model-readiness-workload.md).

## Dashboard

| Screen | What it shows |
|---|---|
| Home | A short summary of the system and Sentinel's latest findings |
| Overview | Health of every service, the slowest `p95` latency and active faults |
| Services | HTTP, runtime, database and queue metrics of the selected service |
| Incidents | Related anomalies, technical evidence, nearby releases and the root cause suggestion |
| Experiments | Controlled fault experiments. Shown in the demo project and run by developers only |
| Setup | Ingestion keys, connection snippets and a live connection check |

The top bar holds the project switcher, the language menu and the theme toggle. When a
metric has not been observed yet, the dashboard shows it as missing instead of inventing
a zero.

## Projects, plans and ingestion keys

Every account owns one or more projects (workspaces). Telemetry, incidents and services
always belong to exactly one project, and every query is scoped by project, service and
environment.

| Plan | Projects per account |
|---|---|
| Free | 1 |
| Premium | 5 |
| Enterprise | No fixed limit |

Plans do not limit the number of services. A plan is changed by an administrator with
`set_account_plan` or `set_workspace_plan`.

Each project issues its own ingestion keys (`snt_…`). A key is shown once, can be revoked
at any time and decides which project the data belongs to. The Setup page walks through
three ways to connect a service (directly from the SDK, through Docker Compose, or through
an existing Collector) and checks for the first incoming service. See
[docs/guides/connect-services.md](docs/guides/connect-services.md).

## Telemetry and detection pipeline

```text
Raw telemetry event (3 days by default, RAW_TELEMETRY_RETENTION_DAYS)
        ↓
1-minute aggregate
        ↓
5-minute features.v2 window (lags, rolling statistics, time and dependency context)
        ↓
Static threshold / Median-MAD / active Isolation Forest
        ↓
Detection decision → incident → optional root cause suggestion
```

Missing signals stay `NULL` instead of becoming zero. Every detection decision records
its input event IDs, model version and configuration. Training a new Isolation Forest
model and activating it are separate steps, and activation always needs a person.

Further reading:

- [Telemetry and OTLP](telemetry/README.md)
- [Feature pipeline](docs/telemetry/feature-pipeline.md)
- [Anomaly detection and controlled faults](docs/detection/anomaly-detection-and-faults.md)
- [External validation on RCAEval and PetShop](docs/detection/external-validation.md)

To build feature windows from existing aggregate history right away (safe to repeat,
rows are upserted):

```bash
docker compose exec api python manage.py shell -c '
from demo.models import TelemetryAggregate
from demo.telemetry_pipeline import backfill_feature_windows
first = TelemetryAggregate.objects.order_by("window_start").values_list("window_start", flat=True).first()
last = TelemetryAggregate.objects.order_by("-window_start").values_list("window_start", flat=True).first()
print(backfill_feature_windows(first, last) if first and last else 0)
'
```

## Incidents and root cause suggestions

Incidents move through `open → investigating → resolved`, and every status change records
who made it and when. An operator can ask for a root cause suggestion on any incident:

- A Celery task builds a bounded context with at most 20 technical records. Services,
  releases and evidence are replaced with temporary aliases. Timestamps, trace IDs,
  deployment IDs and incident IDs stay local.
- The provider must answer with a probable cause, a confidence level, the evidence IDs it
  relies on, alternative hypotheses and next steps. Unknown evidence IDs or malformed
  output are rejected.
- The suggestion is written in the dashboard language (Turkish or English).
- A failed call leaves the incident unchanged. Nothing is remediated automatically.

To enable suggestions, set one provider in `.env` and recreate the worker:

```bash
# OpenAI (default provider)
INCIDENT_LLM_PROVIDER=openai
INCIDENT_LLM_API_KEY=<your key>
INCIDENT_LLM_MODEL=<model name>

# or Google Gemini
INCIDENT_LLM_PROVIDER=gemini
GEMINI_API_KEY=<your key>
```

```bash
docker compose up -d --force-recreate worker
```

Details, including the `deployment.v1` release event contract, are in
[docs/incidents/correlation.md](docs/incidents/correlation.md).

## Management commands

Run each with `docker compose exec api python manage.py <command>`.

| Command | What it does |
|---|---|
| `verify_fault_experiments` | Short smoke run of all eight fault types |
| `run_full_fault_holdout` | Runs every fault type for six minutes under real traffic. Never activates a model |
| `finalize_fault_evaluations` | Scores finished windows and evaluates them against fault ground truth |
| `show_model_scores` | F1 and recall for the active model and the baselines |
| `compare_fault_detectors` | Compares detectors on the same fault windows |
| `model_data_growth` | Reports normal data growth and the training gate (read-only) |
| `incident_noise_report` | Compares how many incidents each correlation rule opens and resolves |
| `benchmark_rcaeval` | Validates Isolation Forest on the public RCAEval dataset (read-only) |
| `benchmark_petshop` | Validates Isolation Forest on the public PetShop dataset (read-only) |
| `set_account_plan` | Sets the plan of every project owned by an account |
| `set_workspace_plan` | Sets the plan of one project |
| `assign_demo_workspace` | Moves rows without a project, operators and seen services into the demo project |
| `ensure_local_additive_schema` | Local schema repair used by the entrypoint. Not run by hand |

The eight fault types are `high_latency`, `error_burst`, `database_slowdown`,
`queue_backlog`, `cpu_spike`, `database_load`, `memory_pressure` and `task_failure`.

## Development

Backend code is copied into the image, so rebuild after a backend change:

```bash
docker compose up -d --build api worker beat
```

The frontend runs with a bind mount and Vite reloads changes on its own.

Tests and checks:

```bash
docker compose run --rm --build --no-deps api python manage.py test sentinel --settings=config.test_settings
PYTHONPATH=demo-services python3 -m unittest common.test_fault common.test_telemetry
docker compose run --rm frontend npm test
docker compose run --rm frontend npm run build
docker compose config --quiet
```

`npm run build` type-checks with `vue-tsc --noEmit` before the Vite build.

Logs:

```bash
docker compose logs -f api worker beat
docker compose logs -f orders-api
```

`docker compose down` stops the stack and keeps the data. `docker compose down -v`
permanently deletes every local database, account and all stored telemetry.

## Troubleshooting

| Symptom | What to check |
|---|---|
| The dashboard does not open | `docker compose ps` shows `api` and `frontend` running |
| Sign-in fails | Create the account with `createsuperuser` or check the [operator group](docs/guides/operator-access.md) |
| No telemetry appears | `SENTINEL_OTLP_INGEST_KEY` is set, traffic is running, then `docker compose logs otel-collector api` |
| The Collector uses old settings | `docker compose restart otel-collector` |
| Backend code looks outdated | `docker compose up -d --build api worker beat` |
| No root cause suggestion | The provider key is set and the worker was recreated after the change |
| A port is already in use | Stop the conflicting process or change the host port in `docker-compose.yml` |

## Contributing

Read [CLAUDE.md](CLAUDE.md) before making a change. `AGENTS.md` points to it. Significant
work follows the spec workflow in [specs/README.md](specs/README.md):
`draft → active → done`, with finished specs moved to `specs/archive/`.

| Branch | Use |
|---|---|
| `feature/<topic>` | New functionality |
| `fix/<topic>` | Bug fixes |
| `chore/<topic>` | Tooling, CI and maintenance |

Branches are cut from `core-development` and merged back into it through a pull request.
`core-development` is merged into `main` for a release. Merged branches are deleted.
Commit subjects use `<type>: <short subject>` with a `Spec: <slug>` trailer.

## Continuous integration

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs three jobs in parallel on
every pull request to `core-development` or `main` and on every push to those branches:

| Job | What it runs |
|---|---|
| `backend` | Django tests (SQLite, `config.test_settings`) and the demo service tests |
| `frontend` | `npm ci`, `npm test`, `npm run build` (vue-tsc and Vite) |
| `runtime-smoke` | Whitespace check on changed lines, Compose validation, full stack start with `.env.example`, API and dashboard responses, cleanup in every case |

All three jobs are required checks on both branches. CI uses only the sample values in
`.env.example` and needs no secrets or external services. Delivery (CD) will get its own
spec when the application goes live.

## Documentation

[docs/README.md](docs/README.md) indexes the guides, the telemetry and detection
references, and dated experiment reports in `docs/history/`. Some guides under `docs/`
are written in Turkish.
