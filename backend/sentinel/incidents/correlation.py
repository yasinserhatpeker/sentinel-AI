"""Deterministic, scoped correlation of completed five-minute detector windows.

Rules (``incident-correlation.v4``):

- One *counting* decision per service window: the Isolation Forest decision when the active
  model scored the window, otherwise the preferred baseline decision. Other decisions stay
  stored and visible but do not open or extend incidents.
- A new incident needs counting anomalies of the same service in two adjacent windows, or a
  single critical one. An anomaly of a member service within 15 minutes joins the incident.
- A neighbouring service joins through a dependency only while a related member is itself
  anomalous and sustained: critical, or anomalous in two windows of the last 15 minutes. An
  incident of lone warnings does not absorb a neighbour's new fault.
- The root service follows the evidence: after each join it is the member whose own signals
  changed meaningfully first (``root_cause_engine``); a change is a timeline event.
- An ``open`` incident is resolved by the system once every member service has three
  consecutive normal windows after the incident's last anomaly.
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from datetime import timedelta

from django.db import connection, transaction
from django.utils import timezone

from ..workspaces.service_map import dependency_graph
from ..models import DetectionDecision, Incident, IncidentMembership, IncidentTimelineEvent
from ..notifications import dispatch as notifications
from ..workspaces.scope import current_workspace_id

CORRELATION_WINDOW = timedelta(minutes=15)
CORRELATION_VERSION = "incident-correlation.v4"
# v3: a dependency joins only while a related member service is itself anomalous in the same
# or the previous window. A stale incident no longer absorbs a fresh fault next door.
DEPENDENCY_ACTIVE_WINDOW = timedelta(minutes=5)
# v4: the root is recomputed on join, a dependency joins only a sustained member, and a single
# critical window opens an incident.
SUSTAINED_WINDOWS = 2
FEATURE_WINDOW = timedelta(minutes=5)
QUIET_WINDOWS_TO_RESOLVE = 3
AUTO_RESOLVE_RULE = "three_normal_windows"
# Bounds the five-minute task; an incident without a quiet run in this time stays with the operator.
QUIET_SEARCH_LIMIT = timedelta(hours=24)
DETECTOR_PRIORITY = {"isolation_forest": 0, "static_threshold": 1, "median_mad": 2}
SEVERITY_PRIORITY = {"normal": 0, "warning": 1, "critical": 2}


def related_services(left: str, right: str, graph: dict[str, frozenset[str]] | None = None) -> bool:
    """Same service, or one calls the other in the project's service map."""

    if graph is None:
        graph = dependency_graph()
    return left == right or right in graph.get(left, ()) or left in graph.get(right, ())


def _lock_environment(environment: str) -> None:
    """Serialize incident creation across workers without a broad table lock."""

    if connection.vendor != "postgresql":
        return
    scope = f"incident:{current_workspace_id()}:{environment}"
    key = int.from_bytes(hashlib.sha256(scope.encode()).digest()[:8], "big", signed=True)
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [key])


def _preference(decision: DetectionDecision) -> tuple:
    return (
        DETECTOR_PRIORITY.get(decision.detector_type, 9),
        -SEVERITY_PRIORITY.get(decision.severity, 0),
        str(decision.pk),
    )


def counting_decision(decisions) -> DetectionDecision | None:
    """The one decision of a service window that counts for incidents.

    The Isolation Forest decision takes precedence over the baselines. Among the decisions
    that remain, an anomalous one is preferred by detector priority and severity.
    """

    decisions = list(decisions)
    forest = [item for item in decisions if item.detector_type == "isolation_forest"]
    pool = forest or decisions
    if not pool:
        return None
    anomalous = [item for item in pool if item.is_anomaly]
    return min(anomalous or pool, key=_preference)


def counting_decisions(queryset) -> dict[tuple[str, str, object], DetectionDecision]:
    """Counting decision per (environment, service, window start) for a decision queryset."""

    grouped: dict[tuple[str, str, object], list[DetectionDecision]] = defaultdict(list)
    for decision in queryset.select_related("feature"):
        grouped[(decision.environment, decision.service, decision.feature.window_start)].append(decision)
    return {key: chosen for key, items in grouped.items() if (chosen := counting_decision(items)) is not None}


def _is_linked(decision: DetectionDecision) -> bool:
    return IncidentMembership.objects.filter(
        decision__environment=decision.environment,
        decision__service=decision.service,
        decision__feature__window_start=decision.feature.window_start,
    ).exists()


def correlate_window(window_start, *, environment: str | None = None) -> int:
    """Correlate the counting anomalies of one window; repeated or late delivery is harmless."""

    queryset = DetectionDecision.objects.filter(
        feature__window_start__in=(window_start - FEATURE_WINDOW, window_start, window_start + FEATURE_WINDOW)
    )
    if environment is not None:
        queryset = queryset.filter(environment=environment)
    counting = counting_decisions(queryset)

    linked = 0
    current = sorted(
        (decision for (env, service, start), decision in counting.items() if start == window_start and decision.is_anomaly),
        key=lambda item: (item.environment, item.service),
    )
    for decision in current:
        neighbours = [
            counting.get((decision.environment, decision.service, window_start + offset))
            for offset in (-FEATURE_WINDOW, FEATURE_WINDOW)
        ]
        confirmations = [item for item in neighbours if item is not None and item.is_anomaly]
        linked += attach_decision(decision, confirmations=confirmations)
    return linked


def _related_incident(decision: DetectionDecision) -> tuple[Incident | None, str]:
    observed_at = decision.feature.window_start
    eligible = Incident.objects.filter(
        environment=decision.environment,
        status__in=(Incident.Status.OPEN, Incident.Status.INVESTIGATING),
        started_at__lte=observed_at + CORRELATION_WINDOW,
        last_seen_at__gte=observed_at - CORRELATION_WINDOW,
    ).order_by("-last_seen_at", "id")
    for candidate in eligible:
        # The service's own last anomaly counts, not the incident's: a service that has been
        # quiet for 15 minutes starts a new incident even while a neighbour keeps this one open.
        if candidate.memberships.filter(
            decision__service=decision.service,
            decision__feature__window_start__gte=observed_at - CORRELATION_WINDOW,
            decision__feature__window_start__lte=observed_at + CORRELATION_WINDOW,
        ).exists():
            return candidate, "same_service_within_15m"
    graph = dependency_graph()
    for candidate in eligible:
        active = set(candidate.memberships.filter(
            decision__feature__window_start__gte=observed_at - DEPENDENCY_ACTIVE_WINDOW,
            decision__feature__window_start__lte=observed_at + FEATURE_WINDOW,
        ).values_list("decision__service", flat=True))
        related = [service for service in active if related_services(decision.service, service, graph)]
        if any(_sustained(candidate, service, observed_at) for service in related):
            return candidate, "active_dependency"
    return None, ""


def _sustained(incident: Incident, service: str, observed_at) -> bool:
    """A member service that is critical, or anomalous in two windows of the last 15 minutes.

    Read from the service's counting decisions, not from memberships, so the order in which
    decisions of one window are correlated does not change the answer.
    """

    counting = counting_decisions(DetectionDecision.objects.filter(
        environment=incident.environment, service=service,
        feature__window_start__gte=observed_at - CORRELATION_WINDOW,
        feature__window_start__lte=observed_at + FEATURE_WINDOW,
    ))
    anomalous = [decision for decision in counting.values() if decision.is_anomaly]
    if any(decision.severity == "critical" for decision in anomalous):
        return True
    return len({decision.feature.window_start for decision in anomalous}) >= SUSTAINED_WINDOWS


def _update_root(incident: Incident, occurred_at) -> None:
    """Move the root to the member whose own signals changed meaningfully first."""

    from .root_cause_engine import ROOT_RULE, incident_root

    root, decision_ids = incident_root(incident)
    if root is None or root == incident.root_service:
        return
    previous = incident.root_service
    incident.root_service = root
    incident.save(update_fields=["root_service", "updated_at"])
    IncidentTimelineEvent.objects.create(
        incident=incident, event_type="root_changed", occurred_at=occurred_at,
        details={"rule": ROOT_RULE, "from": previous, "to": root, "decision_ids": decision_ids},
    )


def _link(incident: Incident, decision: DetectionDecision, reason: str, *, notify: bool = True) -> None:
    observed_at = decision.feature.window_start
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
        if notify:
            notifications.emit(incident, "incident.severity_raised", decision.severity)
    if fields:
        incident.save(update_fields=[*fields, "updated_at"])
    IncidentMembership.objects.create(incident=incident, decision=decision, correlation_reason=reason)
    IncidentTimelineEvent.objects.create(
        incident=incident, event_type="anomaly_linked", occurred_at=observed_at,
        decision=decision, details={"rule": reason, "window_start": observed_at.isoformat()},
    )


@transaction.atomic
def attach_decision(decision: DetectionDecision, *, confirmations=()) -> int:
    """Link a counting anomaly; returns how many decisions were linked.

    Without a related open incident a new one opens when an adjacent window of the same
    service confirms the anomaly (both are linked, the earlier first) or, alone, when the
    anomaly is critical.
    """

    if not decision.is_anomaly:
        return 0
    _lock_environment(decision.environment)
    if _is_linked(decision):
        return 0

    incident, reason = _related_incident(decision)
    if incident is not None:
        _link(incident, decision, reason)
        _update_root(incident, decision.feature.window_start)
        return 1

    confirmation = next((item for item in sorted(confirmations, key=lambda item: item.feature.window_start)
                         if item.is_anomaly and not _is_linked(item)), None)
    if confirmation is None:
        if decision.severity != "critical":
            return 0
        incident = Incident.objects.create(
            environment=decision.environment, root_service=decision.service, severity=decision.severity,
            started_at=decision.feature.window_start, last_seen_at=decision.feature.window_start,
            correlation_version=CORRELATION_VERSION,
        )
        IncidentTimelineEvent.objects.create(
            incident=incident, event_type="opened", occurred_at=decision.feature.window_start,
            details={"decision_id": str(decision.pk), "rule": "single_critical_window"},
        )
        _link(incident, decision, "single_critical_window", notify=False)
        notifications.emit(incident, "incident.opened")
        return 1
    first, second = sorted((confirmation, decision), key=lambda item: item.feature.window_start)
    incident = Incident.objects.create(
        environment=decision.environment, root_service=decision.service,
        severity=first.severity, started_at=first.feature.window_start, last_seen_at=first.feature.window_start,
        correlation_version=CORRELATION_VERSION,
    )
    IncidentTimelineEvent.objects.create(
        incident=incident, event_type="opened", occurred_at=first.feature.window_start,
        details={"decision_id": str(first.pk), "confirmed_by": str(second.pk), "rule": "two_adjacent_windows"},
    )
    # The opening message carries the severity after both links, so there is no separate raise.
    _link(incident, first, "confirmed_two_windows", notify=False)
    _link(incident, second, "confirmed_two_windows", notify=False)
    notifications.emit(incident, "incident.opened")
    return 2


def quiet_run_end(windows, after) -> tuple[object, list] | None:
    """End of the first run of three consecutive normal windows after ``after``.

    ``windows`` is an ordered iterable of ``(window_start, counting_decision)``. A gap or an
    anomaly restarts the run. Returns the end time and the decisions of the run.
    """

    run: list = []
    for start, decision in windows:
        if start <= after:
            continue
        if decision.is_anomaly:
            run = []
            continue
        if run and start - run[-1][0] != FEATURE_WINDOW:
            run = []
        run.append((start, decision))
        if len(run) == QUIET_WINDOWS_TO_RESOLVE:
            return run[-1][0] + FEATURE_WINDOW, [item for _, item in run]
    return None


def _service_windows(environment: str, service: str, after, until):
    queryset = DetectionDecision.objects.filter(
        environment=environment, service=service,
        feature__window_start__gt=after, feature__window_start__lte=min(until, after + QUIET_SEARCH_LIMIT),
    )
    counting = counting_decisions(queryset)
    return sorted(((start, decision) for (_, _, start), decision in counting.items()), key=lambda item: item[0])


def resolve_quiet_incidents(*, environment: str | None = None, now=None) -> int:
    """Resolve ``open`` incidents whose services all returned to normal; safe to repeat."""

    now = now or timezone.now()
    open_incidents = Incident.objects.filter(status=Incident.Status.OPEN)
    if environment is not None:
        open_incidents = open_incidents.filter(environment=environment)
    resolved = 0
    for incident_id in open_incidents.order_by("last_seen_at", "id").values_list("id", flat=True):
        resolved += _resolve_if_quiet(incident_id, now)
    return resolved


@transaction.atomic
def _resolve_if_quiet(incident_id, now) -> int:
    incident = Incident.objects.filter(pk=incident_id).first()
    if incident is None:
        return 0
    _lock_environment(incident.environment)
    incident = Incident.objects.select_for_update().get(pk=incident_id)
    if incident.status != Incident.Status.OPEN:
        return 0
    services = sorted(set(incident.memberships.values_list("decision__service", flat=True)))
    if not services:
        return 0
    resolved_at = None
    evidence = []
    for service in services:
        run = quiet_run_end(_service_windows(incident.environment, service, incident.last_seen_at, now), incident.last_seen_at)
        if run is None:
            return 0
        end, decisions = run
        resolved_at = end if resolved_at is None or end > resolved_at else resolved_at
        evidence.append({
            "service": service,
            "window_starts": [item.feature.window_start.isoformat() for item in decisions],
            "decision_ids": [str(item.pk) for item in decisions],
        })
    incident.status = Incident.Status.RESOLVED
    incident.resolved_at = resolved_at
    incident.save(update_fields=["status", "resolved_at", "updated_at"])
    IncidentTimelineEvent.objects.create(
        incident=incident, event_type="auto_resolved", occurred_at=resolved_at, actor="system",
        details={"rule": AUTO_RESOLVE_RULE, "services": services, "windows": evidence},
    )
    notifications.emit(incident, "incident.resolved")
    return 1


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
    if next_status == Incident.Status.RESOLVED:
        notifications.emit(incident, "incident.resolved")
    return incident
