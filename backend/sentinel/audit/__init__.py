"""The one audit writer. Call it inside the transaction that makes the change.

Summaries are allow-listed per action and bounded, so a token, key, password or telemetry
value cannot reach the trail by accident.
"""

from __future__ import annotations

import hashlib
import hmac
import json

from django.conf import settings

from ..common.middleware import current_request_id
from ..models import AuditEntry

SUMMARY_MAX_BYTES = 2048
VALUE_MAX_CHARS = 200
# Action → summary keys it may carry. An action not listed here cannot be recorded.
SUMMARY_KEYS: dict[str, tuple[str, ...]] = {
    "incident.status_changed": ("from", "to"),
    "incident.analysis_requested": ("language",),
    "incident.owner_changed": ("from", "to"),
    "key.created": ("prefix", "label"),
    "key.revoked": ("prefix",),
    "workspace.created": ("name", "plan"),
    "workspace.renamed": ("from", "to"),
    "workspace.reset": ("revoked_keys", "cleared_services"),
    "workspace.retention_changed": ("from", "to"),
    "service_map.changed": ("services", "edges"),
    "member.invited": ("role",),
    "member.invitation_revoked": ("role",),
    "member.joined": ("role", "username"),
    "member.role_changed": ("username", "from", "to"),
    "member.removed": ("username", "role"),
    "fault.started": ("service", "fault_type", "duration_seconds"),
    "fault.stopped": ("service", "fault_type"),
    "fault.repeated": ("service", "fault_type"),
    "fault.targets_changed": ("targets",),
    "sso.configured": ("issuer_host", "default_role", "require_sso"),
    "sso.updated": ("issuer_host", "default_role", "require_sso"),
    "sso.removed": ("issuer_host",),
    "sso.signed_in": ("role", "created"),
    "sso.sign_in_refused": ("code", "username_hash"),
    "sso.linked": ("issuer_host",),
    "notification.channel_created": ("kind", "name", "events", "min_severity", "enabled"),
    "notification.channel_updated": ("kind", "name", "events", "min_severity", "enabled"),
    "notification.channel_deleted": ("kind", "name", "events", "min_severity", "enabled"),
    "notification.channel_tested": ("kind", "name", "status", "error_code"),
    "model.trained": ("service", "model_version"),
    "model.activated": ("service", "model_version"),
    "account.signed_up": (),
    "account.signed_in": (),
    "account.signed_out": (),
    "account.sign_in_failed": ("username_hash",),
    "account.profile_updated": ("fields",),
}


class AuditSummaryRejected(ValueError):
    pass


def _bounded(action: str, summary: dict | None) -> dict:
    allowed = SUMMARY_KEYS[action]
    bounded = {}
    for key, value in (summary or {}).items():
        if key not in allowed:
            raise AuditSummaryRejected(f"audit_summary_key_not_allowed:{action}:{key}")
        if value is not None and not isinstance(value, (str, int, float, bool)):
            raise AuditSummaryRejected(f"audit_summary_value_type:{action}:{key}")
        bounded[key] = value[:VALUE_MAX_CHARS] if isinstance(value, str) else value
    if len(json.dumps(bounded, ensure_ascii=False).encode()) > SUMMARY_MAX_BYTES:
        raise AuditSummaryRejected(f"audit_summary_too_large:{action}")
    return bounded


def _actor(user) -> tuple[object | None, str]:
    if user is None or not getattr(user, "is_authenticated", False):
        return None, ""
    if getattr(user, "pk", None) is None:
        # A machine principal (collector, workspace key) has a name, not a user row.
        return None, str(getattr(user, "name", "machine"))[:150]
    return user, user.get_username()[:150]


def record(action: str, *, actor=None, workspace=None, target=None, target_type: str = "", target_id: str = "",
           summary: dict | None = None) -> AuditEntry:
    """Write one audit entry. ``workspace`` is None only for account events."""

    if action not in SUMMARY_KEYS:
        raise AuditSummaryRejected(f"audit_action_unknown:{action}")
    if (workspace is None) != action.startswith("account."):
        raise AuditSummaryRejected(f"audit_workspace_mismatch:{action}")
    if target is not None:
        target_type = target_type or target._meta.model_name
        target_id = target_id or str(target.pk)
    user, label = _actor(actor)
    return AuditEntry.objects.create(
        workspace=workspace, actor=user, actor_label=label, action=action,
        target_type=target_type[:32], target_id=str(target_id)[:64],
        correlation_id=current_request_id() or "", summary=_bounded(action, summary),
    )


def username_hash(username: str) -> str:
    """A keyed hash of an attempted username, so failed sign-ins can be grouped without storing it."""

    return hmac.new(settings.SECRET_KEY.encode(), username.strip().lower().encode(), hashlib.sha256).hexdigest()[:32]


ACCOUNT_RETENTION_DAYS = 365
PURGE_BATCH = 5000


def _delete_in_batches(queryset) -> int:
    deleted = 0
    while True:
        ids = list(queryset.values_list("pk", flat=True)[:PURGE_BATCH])
        if not ids:
            return deleted
        count, _ = AuditEntry.objects.filter(pk__in=ids).delete()
        deleted += count


def purge_expired_entries(now=None) -> int:
    """Delete entries older than each project's retention, and account events older than a year."""

    from datetime import timedelta

    from django.utils import timezone

    from ..models import Workspace

    now = now or timezone.now()
    deleted = 0
    for workspace_id, days in Workspace.objects.values_list("pk", "audit_retention_days"):
        deleted += _delete_in_batches(AuditEntry.objects.filter(workspace_id=workspace_id, occurred_at__lt=now - timedelta(days=days)))
    deleted += _delete_in_batches(AuditEntry.objects.filter(
        workspace__isnull=True, occurred_at__lt=now - timedelta(days=ACCOUNT_RETENTION_DAYS)))
    return deleted
