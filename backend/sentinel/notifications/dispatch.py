"""From an incident change to inbox entries and Slack/Teams messages.

``emit`` runs inside the correlation transaction and only schedules work for after the commit,
so a rolled-back change notifies nobody and detection never waits on a chat service. The unique
keys on the delivery and inbox rows make every step safe to repeat.
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone

from ..auth.permissions import OPERATOR_GROUP
from ..models import (
    NOTIFICATION_EVENTS,
    NOTIFICATION_RETENTION_DAYS,
    Incident,
    NotificationChannel,
    NotificationDelivery,
    NotificationPreference,
    UserNotification,
    WorkspaceMembership,
)
from ..workspaces.scope import DEMO_WORKSPACE_SLUG
from . import channels as rules
from .messages import IncidentSummary, body_for

logger = logging.getLogger("sentinel.notifications")

TIMEOUT_SECONDS = 5
RESPONSE_MAX_BYTES = 64 * 1024
RETRY_DELAYS = (30, 120, 600)
RETRY_AFTER_MAX = 3600
DEFAULT_PREFERENCE = {"in_app_enabled": True, "events": list(NOTIFICATION_EVENTS), "min_severity": "warning"}


def emit(incident: Incident, event: str, severity: str | None = None) -> None:
    """Schedule notifications for an incident change once the transaction commits."""

    if event not in NOTIFICATION_EVENTS:
        raise ValueError(event)
    incident_id, level = str(incident.pk), severity or incident.severity

    def queue():
        from ..tasks import fan_out_incident_event

        fan_out_incident_event.delay(incident_id, event, level)

    transaction.on_commit(queue)


def _summary(incident: Incident) -> IncidentSummary:
    services = sorted(set(incident.memberships.values_list("decision__service", flat=True)))
    return IncidentSummary(
        incident_id=str(incident.pk), workspace_name=incident.workspace.name if incident.workspace_id else "",
        root_service=incident.root_service, services=tuple(services), severity=incident.severity,
        started_at=incident.started_at, resolved_at=incident.resolved_at,
    )


def inbox_recipients(workspace):
    """Members of the project. The demo is also seen by the superuser and legacy operators."""

    users = get_user_model().objects.filter(is_active=True)
    members = users.filter(pk__in=WorkspaceMembership.objects.filter(workspace=workspace).values("user"))
    if workspace.slug != DEMO_WORKSPACE_SLUG:
        return members
    legacy = users.filter(groups__name=OPERATOR_GROUP).exclude(pk__in=WorkspaceMembership.objects.values("user"))
    return (members | users.filter(is_superuser=True) | legacy).distinct()


def preference_for(workspace, user) -> dict:
    row = NotificationPreference.objects.filter(workspace=workspace, user=user).first()
    if row is None:
        return dict(DEFAULT_PREFERENCE)
    return {"in_app_enabled": row.in_app_enabled, "events": list(row.events), "min_severity": row.min_severity}


def _create_once(model, **fields) -> object | None:
    try:
        with transaction.atomic():
            return model.objects.create(**fields)
    except IntegrityError:
        return None


def fan_out(incident_id: str, event: str, severity: str) -> list[str]:
    """Write inbox entries and delivery rows; return the delivery IDs to send."""

    incident = Incident.all_workspaces.select_related("workspace").filter(pk=incident_id).first()
    if incident is None or incident.workspace_id is None:
        return []
    workspace = incident.workspace
    for user in inbox_recipients(workspace):
        preference = preference_for(workspace, user)
        if preference["in_app_enabled"] and rules.wants(preference["events"], preference["min_severity"], event, severity):
            _create_once(UserNotification, workspace=workspace, user=user, incident_id=incident.pk, event=event, severity=severity)
    if not settings.NOTIFICATIONS_ENABLED:
        return []
    deliveries = []
    for channel in NotificationChannel.objects.filter(workspace=workspace, enabled=True):
        if not rules.wants(channel.events, channel.min_severity, event, severity):
            continue
        if event == "incident.resolved" and not NotificationDelivery.objects.filter(
            channel=channel, incident_id=incident.pk, event="incident.opened", status=NotificationDelivery.Status.SENT,
        ).exists():
            continue  # Nobody is told about the end of something they never saw.
        row = _create_once(NotificationDelivery, workspace=workspace, channel=channel, incident_id=incident.pk,
                           event=event, severity=severity)
        if row is not None:
            deliveries.append(str(row.pk))
    return deliveries


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # A redirect could leave the provider's host; it is a failure instead.


_opener = urllib.request.build_opener(_NoRedirect)


class DeliveryError(Exception):
    def __init__(self, code: str, *, retry: bool, retry_after: int | None = None):
        super().__init__(code)
        self.code, self.retry, self.retry_after = code, retry, retry_after


def post(url: str, body: dict) -> None:
    request = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "User-Agent": "SentinelAI-Notifications/1"})
    try:
        with _opener.open(request, timeout=TIMEOUT_SECONDS) as response:
            response.read(RESPONSE_MAX_BYTES)
            if not 200 <= response.status < 300:
                raise DeliveryError(f"http_{response.status}", retry=False)
    except urllib.error.HTTPError as error:
        retry_after = None
        if error.code == 429:
            try:
                retry_after = min(int(error.headers.get("Retry-After", "")), RETRY_AFTER_MAX)
            except ValueError:
                retry_after = None
        raise DeliveryError(f"http_{error.code}", retry=error.code == 429 or error.code >= 500, retry_after=retry_after) from None
    except urllib.error.URLError as error:
        reason = getattr(error, "reason", None)
        code = "tls" if "SSL" in type(reason).__name__ or "CERTIFICATE" in str(reason).upper() else "network"
        raise DeliveryError(code, retry=True) from None
    except TimeoutError:
        raise DeliveryError("timeout", retry=True) from None


def deliver(delivery_id: str, attempt: int) -> int | None:
    """Send one delivery. Returns a retry delay in seconds, or None when finished."""

    row = NotificationDelivery.objects.select_related("channel", "workspace").filter(pk=delivery_id).first()
    if row is None or row.status != NotificationDelivery.Status.PENDING:
        return None
    if not settings.NOTIFICATIONS_ENABLED or not row.channel.enabled:
        _finish(row, NotificationDelivery.Status.FAILED, "disabled")
        return None
    incident = Incident.all_workspaces.select_related("workspace").filter(pk=row.incident_id).first()
    if incident is None:
        _finish(row, NotificationDelivery.Status.FAILED, "incident_gone")
        return None
    row.attempts = attempt + 1
    row.save(update_fields=["attempts"])
    try:
        post(rules.decrypt_url(row.channel.url_encrypted), body_for(row.channel.kind, _summary(incident), row.event, row.channel.language))
    except rules.NotificationsUnavailable as error:
        _finish(row, NotificationDelivery.Status.FAILED, str(error)[:32])
        return None
    except DeliveryError as error:
        if error.retry and attempt < len(RETRY_DELAYS):
            row.error_code = error.code
            row.save(update_fields=["error_code"])
            return error.retry_after or RETRY_DELAYS[attempt]
        _finish(row, NotificationDelivery.Status.FAILED, error.code)
        return None
    _finish(row, NotificationDelivery.Status.SENT, "")
    return None


def _finish(row: NotificationDelivery, status: str, code: str) -> None:
    row.status, row.error_code, row.finished_at = status, code, timezone.now()
    row.save(update_fields=["status", "error_code", "finished_at"])
    logger.info("notification_delivery channel=%s incident=%s event=%s status=%s error=%s attempts=%s",
                row.channel_id, row.incident_id, row.event, status, code or "-", row.attempts)


def send_test(channel: NotificationChannel) -> dict:
    """Send the test message now (no retry) and report the result."""

    if not settings.NOTIFICATIONS_ENABLED:
        return {"status": "failed", "error_code": "notifications_disabled"}
    try:
        post(rules.decrypt_url(channel.url_encrypted), body_for(channel.kind, None, "test", channel.language))
    except rules.NotificationsUnavailable as error:
        return {"status": "failed", "error_code": str(error)}
    except DeliveryError as error:
        return {"status": "failed", "error_code": error.code}
    return {"status": "sent", "error_code": ""}


def purge_old(now=None) -> tuple[int, int]:
    cutoff = (now or timezone.now()) - timedelta(days=NOTIFICATION_RETENTION_DAYS)
    deliveries, _ = NotificationDelivery.objects.filter(created_at__lt=cutoff).delete()
    inbox, _ = UserNotification.objects.filter(created_at__lt=cutoff).delete()
    return deliveries, inbox
