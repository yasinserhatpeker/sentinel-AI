# Data inventory

This document lists what SentinelAI receives and stores, why, and for how long. A test
(`sentinel.tests.platform.test_data_inventory`) fails when a model field is missing here, so a
new field cannot be added without a decision. The rules come from spec
`demo-services-decoupling` (customer data boundary).

## What SentinelAI never receives

- **Source code, files, folders, archives or repository access.** There is no upload endpoint, and
  the API accepts only JSON (OTLP endpoints accept protobuf telemetry).
- From telemetry, all of the following is dropped before storage:
  - source paths, function names and line numbers (`code.*`);
  - exception messages and stack traces, span events and log bodies;
  - SQL and query text, full URLs and query strings;
  - request and response headers and bodies;
  - user identifiers, emails and client IP addresses;
  - process command lines.

  The server keeps an allow-list in `ingestion/otlp.py`. It does not rely on the customer's
  collector.
- Measurement labels are limited to `route`, `method`, `status_class`, `queue`, `outcome` and
  `correlation_id`, each with a fixed shape (`DIMENSION_RULES` in `serializers/ingestion.py`).
  Any other label rejects the batch.

## Secrets

| Secret | Stored as |
|---|---|
| Account password | Django password hash (bcrypt/PBKDF2), never the password |
| Ingestion key `snt_…` | SHA-256 of the secret part, plus a short public prefix |
| Invitation token `sntinv_…` | SHA-256 |
| Refresh token (session) | only its ID (`jti`) and expiry; the token text is blanked before save; expired rows deleted daily |
| Failed sign-in username | keyed HMAC in the audit trail |
| Slack or Teams webhook URL (it embeds the channel's credential) | Fernet-encrypted with `SENTINEL_NOTIFICATION_KEY`; the API shows only host and last four characters; never logged or audited |
| SSO client secret of a project's identity provider | Fernet-encrypted with `SENTINEL_SSO_KEY`; never returned by the API, logged or audited |
| Identity provider ID and access tokens | checked during sign-in and dropped; never stored |
| `DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY`, collector key, `SENTINEL_FAULT_CONTROL_SECRET`, `SENTINEL_NOTIFICATION_KEY`, `SENTINEL_SSO_KEY` | environment only, never in the database |

## Retention

| Data | Kept for |
|---|---|
| Raw telemetry (`sentinel_telemetryevent`, `sentinel_technicalevidence`) | `RAW_TELEMETRY_RETENTION_DAYS` (default 3), deleted hourly |
| Aggregates, features, decisions, incidents, models | for the life of the project; deleted with the project |
| Audit trail | per project, 90 days to 7 years (default 365); account events 365 days |
| Refresh-token records | until they expire (1 day) |
| Notification deliveries and inbox entries | 90 days, deleted daily; inbox and settings of a removed member at once |
| SSO provider settings and linked identities | until the provider, the user or the project is deleted |
| Notification channels and personal notification settings | until deleted, or the project is reset or deleted |
| Accounts and projects | until deleted |

## Tables

Every field of every SentinelAI table, with what it holds. Fields named `workspace` or
`id`, and `created_at`/`updated_at`-style timestamps, are bookkeeping.

### Django and libraries

- `auth_user`: `username`, `email`, `first_name`, `last_name`, `password` (hash), `is_active`,
  `is_staff`, `is_superuser`, `last_login`, `date_joined`. Account essentials.
- `auth_group`, `auth_user_groups`: the legacy `sentinel-operator` group.
- `token_blacklist_outstandingtoken`, `token_blacklist_blacklistedtoken`: refresh-token IDs and
  expiry only (see Secrets).
- `django_session`, `django_content_type`, `django_migrations`: framework bookkeeping; no
  customer content.

### sentinel_workspace
`id`, `name` (project name), `slug`, `plan`, `audit_retention_days`, `created_at`.

### sentinel_workspacemembership
`id`, `user`, `workspace`, `role`, `created_at`.

### sentinel_ingestionkey
`id`, `workspace`, `prefix` (public part), `secret_hash`, `label` (owner-chosen, at most 64 characters), `created_by`, `created_at`, `last_used_at`, `revoked_at`.

### sentinel_workspaceservice
`id`, `workspace`, `environment`, `service`, `first_seen_at`. Service names seen in telemetry.

### sentinel_servicemapentry
`id`, `workspace`, `service`, `description` (owner-written, at most 160 characters), `depends_on` (service names), `updated_at`. The project's declared service map.

### sentinel_workspaceinvitation
`id`, `workspace`, `role`, `token_hash`, `created_by`, `created_at`, `expires_at`, `accepted_by`, `accepted_at`, `revoked_at`.

### sentinel_auditentry
`id`, `workspace`, `actor`, `actor_label` (username at the time), `action`, `target_type`, `target_id`, `occurred_at`, `correlation_id`, `summary` (allow-listed keys per action, at most 2 KB, no secrets).

### sentinel_telemetryevent
`workspace`, `event_id`, `schema_version`, `observed_at`, `ingested_at`, `environment`, `service`, `instance` (container or host name), `deployment_id` (service version), `trace_id`, `metric_name`, `metric_value`, `unit`, `dimensions` (allow-listed labels only), `dimensions_fingerprint`.

### sentinel_telemetryaggregate
`id`, `workspace`, `window_start`, `environment`, `service`, `instance`, `deployment_id`, `metric_name`, `unit`, `dimensions_fingerprint`, `event_count`, `minimum`, `maximum`, `average`, `last_value`, `p50`, `p95`, `p99`, `calculated_at`. Per-minute numbers.

### sentinel_telemetryfeature
`id`, `workspace`, `schema_version`, `window_start`, `environment`, `service`, `source_window_count`, `request_count`, `error_rate`, `latency_p95_ms`, `cpu_average`, `memory_average_mb`, `db_query_p95_ms`, `db_query_count`, `queue_depth_max`, `queue_oldest_age_max_seconds`, `queue_enqueue_count`, `queue_dequeue_count`, `failed_task_count`, `feature_values` (numbers keyed by feature name), `materialized_at`.

### sentinel_technicalevidence
`workspace`, `event_id`, `kind`, `observed_at`, `ingested_at`, `environment`, `service`, `deployment_id`, `trace_id`, `correlation_id`, `event_code` (fixed choices), `severity`, `duration_ms`. No message text.

### sentinel_deploymentevent
`workspace`, `id`, `event_id`, `deployed_at`, `ingested_at`, `environment`, `service`, `deployment_id`, `commit` (hex SHA), `description` (release note written by the customer, at most 160 characters).

### sentinel_detectiondecision
`workspace`, `id`, `feature`, `environment`, `service`, `detector_type`, `detector_version`, `configuration_version`, `model_version`, `score`, `normalized_score`, `threshold`, `is_anomaly`, `severity`, `reasons` (metric names and numbers), `created_at`, `updated_at`.

### sentinel_detectormodel
`workspace`, `id`, `model_version`, `detector_type`, `detector_version`, `feature_schema_version`, `environment`, `service`, `status`, `configuration`, `feature_names`, `sample_count`, `trained_from`, `trained_until`, `artifact_path`, `created_at`, `activated_at`.

### sentinel_sequencejournal
`id`, `workspace`, `schema_version`, `environment`, `service`, `window_end`, `sequence_length`, `feature_ids`, `target_is_anomaly`, `split`, `materialized_at`.

### sentinel_incident
`workspace`, `id`, `environment`, `root_service`, `status`, `severity`, `started_at`, `last_seen_at`, `resolved_at`, `correlation_version`, `owner`, `created_at`, `updated_at`.

### sentinel_incidentmembership
`id`, `incident`, `decision`, `correlation_reason`, `joined_at`.

### sentinel_incidenttimelineevent
`id`, `incident`, `event_type`, `occurred_at`, `actor` (username or system), `decision`, `details` (status and numbers).

### sentinel_incidentanalysis
`id`, `incident`, `status`, `context_version`, `provider_model`, `context` (derived numbers and service names), `result` (the built-in engine's findings), `failure_code`, `requested_by`, `created_at`, `completed_at`. No external LLM call is made (`INCIDENT_LLM_ENABLED` false).

### sentinel_faultexperiment
`workspace`, `id`, `environment`, `service`, `fault_type`, `status`, `parameters` (fault settings), `duration_seconds`, `seed`, `created_by`, `repeated_from`, `created_at`, `started_at`, `expires_at`, `stopped_at`, `recovery_until`, `failure_reason`. Demo only.

### sentinel_faulttarget
`id`, `workspace`, `service`, `control_url` (demo control endpoint on the local network), `fault_types`, `updated_at`. Demo only; no secret (requests are signed with `SENTINEL_FAULT_CONTROL_SECRET` from the environment).

### sentinel_identityprovider
`id`, `workspace`, `issuer`, `client_id`, `client_secret_encrypted` (encrypted), `default_role`, `group_claim`, `group_roles` (group name or ID to role), `only_mapped_groups`, `require_sso`, `break_glass_user`, `created_at`, `updated_at`.

### sentinel_externalidentity
`id`, `provider`, `user`, `subject` (the provider's ID for the person), `email_at_sign_in`, `last_sign_in_at`, `created_at`. No tokens, no groups.

### sentinel_notificationchannel
`id`, `workspace`, `kind`, `name`, `url_encrypted` (webhook URL, encrypted), `url_hint`, `events`, `min_severity`, `language`, `enabled`, `created_by`, `created_at`, `updated_at`.

### sentinel_notificationdelivery
`id`, `workspace`, `channel`, `incident_id`, `event`, `severity`, `status`, `attempts`, `error_code` (short code such as `http_404`), `created_at`, `finished_at`. No message text.

### sentinel_usernotification
`id`, `workspace`, `user`, `incident_id`, `event`, `severity`, `created_at`, `read_at`. No message text.

### sentinel_notificationpreference
`id`, `workspace`, `user`, `in_app_enabled`, `events`, `min_severity`, `updated_at`.

### sentinel_savedview
`id`, `workspace`, `user`, `name`, `filter`, `created_at`, `updated_at`. A person's named Olaylar filter; deleted with the user or when they leave the workspace.

### sentinel_userprofile
`id`, `user`, `language`, `theme`, `updated_at`. Dashboard language and theme for one person; deleted with the user.

### sentinel_groundtruthwindow
`id`, `workspace`, `experiment`, `environment`, `service`, `window_start`, `label`, `fault_severity`, `materialized_at`. Demo only.

### sentinel_detectorevaluation
`workspace`, `id`, `experiment`, `detector_type`, `detector_version`, `configuration_version`, `model_version`, `true_positive`, `false_positive`, `true_negative`, `false_negative`, `precision`, `recall`, `f1_score`, `false_positive_rate`, `detection_delay_seconds`, `recovery_delay_seconds`, `evaluated_at`. Demo only.
