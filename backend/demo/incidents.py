"""Deterministic, scoped correlation of completed five-minute detector windows."""

from __future__ import annotations

import hashlib
from datetime import timedelta

from django.db import connection, transaction
from django.utils import timezone

from .models import DetectionDecision, Incident, IncidentMembership, IncidentTimelineEvent
from .workspace_scope import current_workspace_id

CORRELATION_WINDOW = timedelta(minutes=15)
CORRELATION_VERSION = "incident-correlation.v1"
DEPENDENCIES = {
    "orders-api": {"payments-api"},
    "payments-api": {"inventory-api"},
    "inventory-api": {"notifications-api"},
    "notifications-api": {"reporting-worker"},
    "reporting-worker": set(),
}
DETECTOR_PRIORITY = {"isolation_forest": 0, "static_threshold": 1, "median_mad": 2}
SEVERITY_PRIORITY = {"normal": 0, "warning": 1, "critical": 2}


def related_services(left: str, right: str) -> bool:
    return left == right or right in DEPENDENCIES.get(left, set()) or left in DEPENDENCIES.get(right, set())


def _lock_environment(environment: str) -> None:
    """Serialize incident creation across workers without a broad table lock."""

    if connection.vendor != "postgresql":
        return
    scope = f"incident:{current_workspace_id()}:{environment}"
    key = int.from_bytes(hashlib.sha256(scope.encode()).digest()[:8], "big", signed=True)
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [key])


def correlate_window(window_start, *, environment: str | None = None) -> int:
    """Correlate newly scored decisions; repeated delivery is harmless."""

    queryset = DetectionDecision.objects.filter(is_anomaly=True, feature__window_start=window_start)
    if environment is not None:
        queryset = queryset.filter(environment=environment)
    candidates = list(queryset.select_related("feature").order_by("environment", "service", "id"))
    preferred: dict[int, DetectionDecision] = {}
    for decision in candidates:
        current = preferred.get(decision.feature_id)
        if current is None or (
            DETECTOR_PRIORITY.get(decision.detector_type, 9), -SEVERITY_PRIORITY.get(decision.severity, 0), str(decision.pk)
        ) < (
            DETECTOR_PRIORITY.get(current.detector_type, 9), -SEVERITY_PRIORITY.get(current.severity, 0), str(current.pk)
        ):
            preferred[decision.feature_id] = decision

    linked = 0
    for decision in sorted(preferred.values(), key=lambda item: (item.feature.window_start, item.service)):
        if attach_decision(decision):
            linked += 1
    return linked


@transaction.atomic
def attach_decision(decision: DetectionDecision) -> bool:
    """Create one membership and one timeline event for a real anomaly."""

    if not decision.is_anomaly:
        return False
    _lock_environment(decision.environment)
    if IncidentMembership.objects.filter(decision__feature_id=decision.feature_id).exists():
        return False

    observed_at = decision.feature.window_start
    eligible = Incident.objects.filter(
        environment=decision.environment,
        status__in=(Incident.Status.OPEN, Incident.Status.INVESTIGATING),
        started_at__lte=observed_at + CORRELATION_WINDOW,
        last_seen_at__gte=observed_at - CORRELATION_WINDOW,
    ).order_by("-last_seen_at", "id")
    incident = None
    reason = "first_anomaly"
    for candidate in eligible:
        services = set(candidate.memberships.values_list("decision__service", flat=True))
        if decision.service in services:
            incident, reason = candidate, "same_service_within_15m"
            break
        if any(related_services(decision.service, service) for service in services):
            incident, reason = candidate, "dependency_within_15m"
            break

    if incident is None:
        incident = Incident.objects.create(
            environment=decision.environment, root_service=decision.service,
            severity=decision.severity, started_at=observed_at, last_seen_at=observed_at,
            correlation_version=CORRELATION_VERSION,
        )
        IncidentTimelineEvent.objects.create(
            incident=incident, event_type="opened", occurred_at=observed_at,
            details={"decision_id": str(decision.pk)},
        )
    else:
        fields = []
        if observed_at > incident.last_seen_at:
            incident.last_seen_at = observed_at
            fields.append("last_seen_at")
        if observed_at < incident.started_at:
            incident.started_at = observed_at
            fields.append("started_at")
        if SEVERITY_PRIORITY.get(decision.severity, 0) > SEVERITY_PRIORITY.get(incident.severity, 0):
            incident.severity = decision.severity
            fields.append("severity")
        if fields:
            incident.save(update_fields=[*fields, "updated_at"])

    IncidentMembership.objects.create(incident=incident, decision=decision, correlation_reason=reason)
    IncidentTimelineEvent.objects.create(
        incident=incident, event_type="anomaly_linked", occurred_at=observed_at,
        decision=decision, details={"rule": reason, "window_start": observed_at.isoformat()},
    )
    return True


@transaction.atomic
def transition_incident(incident: Incident, next_status: str, actor: str) -> Incident:
    """Operator status flow, serialized with correlation for the same environment."""

    _lock_environment(incident.environment)
    incident = Incident.objects.select_for_update().get(pk=incident.pk)
    allowed = {
        Incident.Status.OPEN: {Incident.Status.INVESTIGATING, Incident.Status.RESOLVED},
        Incident.Status.INVESTIGATING: {Incident.Status.RESOLVED},
        Incident.Status.RESOLVED: set(),
    }
    if next_status not in allowed[incident.status]:
        raise ValueError("incident_status_transition_invalid")
    previous = incident.status
    incident.status = next_status
    if next_status == Incident.Status.RESOLVED:
        incident.resolved_at = timezone.now()
    incident.save(update_fields=["status", "resolved_at", "updated_at"])
    IncidentTimelineEvent.objects.create(
        incident=incident, event_type="status_changed", occurred_at=timezone.now(),
        actor=actor[:96], details={"from": previous, "to": next_status},
    )
    return incident
