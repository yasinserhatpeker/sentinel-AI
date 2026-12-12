"""Read-only evidence for the incident page: what is different, and similar past incidents.

Spec incident-page-evidence. Nothing here writes, and nothing here is sent to the LLM.
"""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.db.models import Count, Q
from django.utils import timezone

from ..models import Incident, IncidentTimelineEvent, TechnicalEvidence, TelemetryFeature
from .analysis import decision_context
from .correlation import FEATURE_WINDOW
from .root_cause_engine import incident_finding

DIFFERENCE_VERSION = "incident-difference.v1"
SIMILAR_VERSION = "incident-similar.v1"

# The incident window matches the analysis context; normal is the hour before it.
INCIDENT_LEAD_IN = timedelta(minutes=5)
INCIDENT_TAIL = timedelta(minutes=10)
NORMAL_SPAN = timedelta(minutes=60)
# Below these counts a share says more about chance than about the incident.
MIN_WINDOW_RECORDS = 20
MIN_BAD_RECORDS = 5
MIN_LIFT = 0.20
DIFFERENCE_ROWS = 5
DIMENSIONS = ("deployment_id", "event_code", "service")
SIMILAR_LIMIT = 3
# Only the newest earlier incidents of the same root service are read, so the request stays bounded.
SIMILAR_CANDIDATES = 10


def _windows(incident: Incident) -> tuple[tuple, tuple]:
    start = incident.started_at - INCIDENT_LEAD_IN
    end = incident.last_seen_at + INCIDENT_TAIL
    return (start, end), (start - NORMAL_SPAN, start)


def _slow_thresholds(normal, services: list[str]) -> dict[str, float]:
    """Each service's p95 span duration in the normal window: slower spans count as bad."""

    thresholds = {}
    spans = normal.filter(kind=TechnicalEvidence.Kind.SPAN, duration_ms__isnull=False)
    for service in services:
        rows = spans.filter(service=service)
        total = rows.count()
        if total:
            index = min(total - 1, int(total * 0.95))
            thresholds[service] = rows.order_by("duration_ms").values_list("duration_ms", flat=True)[index]
    return thresholds


def _bad(thresholds: dict[str, float]) -> Q:
    rule = Q(kind=TechnicalEvidence.Kind.LOG, severity="error")
    for service, limit in thresholds.items():
        rule |= Q(kind=TechnicalEvidence.Kind.SPAN, service=service, duration_ms__gt=limit)
    return rule


def _counts(rows, dimension: str) -> dict[str, int]:
    return {
        row[dimension]: row["n"]
        for row in rows.exclude(**{dimension: ""}).values(dimension).annotate(n=Count("pk"))
    }


def incident_difference(incident: Incident, now=None) -> dict:
    """Which release, error code or member service the bad records come from more often than before.

    A bad record is an error log or a span slower than its service's normal p95. Its share among
    the incident's bad records is compared with the same value's share among all records in the
    hour before the incident, without flagged windows. That keeps one version everywhere at zero
    lift, and a release that appears only in the incident at the top.
    """

    services, _, _, _ = decision_context(incident)
    (start, end), (normal_start, normal_end) = _windows(incident)
    now = now or timezone.now()
    retained = incident.started_at >= now - timedelta(days=settings.RAW_TELEMETRY_RETENTION_DAYS)
    base = TechnicalEvidence.objects.filter(workspace=incident.workspace, environment=incident.environment, service__in=services)
    current = base.filter(observed_at__gte=start, observed_at__lt=end)
    normal = base.filter(observed_at__gte=normal_start, observed_at__lt=normal_end)
    # Flagged five-minute windows are not normal, even before the incident opened.
    flagged = TelemetryFeature.objects.filter(
        workspace=incident.workspace, environment=incident.environment, service__in=services,
        window_start__gte=normal_start - FEATURE_WINDOW, window_start__lt=normal_end,
        detection_decisions__is_anomaly=True,
    ).values_list("service", "window_start").distinct()
    for service, window_start in flagged:
        normal = normal.exclude(service=service, observed_at__gte=window_start, observed_at__lt=window_start + FEATURE_WINDOW)

    thresholds = _slow_thresholds(normal, services)
    bad = current.filter(_bad(thresholds))
    totals = {"incident": current.count(), "normal": normal.count()}
    bad_total = bad.count()
    normal_bad = normal.filter(_bad(thresholds)).count()
    short = "incident" if totals["incident"] < MIN_WINDOW_RECORDS else "normal" if totals["normal"] < MIN_WINDOW_RECORDS else None

    rows = []
    if retained and short is None and bad_total >= MIN_BAD_RECORDS:
        for dimension in DIMENSIONS:
            # One member service carries no information about which service differs.
            if dimension == "service" and len(services) < 2:
                continue
            incident_counts = _counts(bad, dimension)
            normal_counts = _counts(normal, dimension)
            for value, count in incident_counts.items():
                if count < MIN_BAD_RECORDS:
                    continue
                incident_share = count / bad_total
                normal_share = normal_counts.get(value, 0) / totals["normal"]
                if incident_share - normal_share >= MIN_LIFT:
                    rows.append({
                        "dimension": dimension, "value": value,
                        "incident_share": round(incident_share, 3), "normal_share": round(normal_share, 3),
                        "incident_count": count, "normal_count": normal_counts.get(value, 0),
                    })
        rows.sort(key=lambda row: (-(row["incident_share"] - row["normal_share"]), row["dimension"], row["value"]))
        rows = rows[:DIFFERENCE_ROWS]

    return {
        "schema_version": DIFFERENCE_VERSION, "incident_id": str(incident.pk),
        "retained": retained, "services": services,
        "incident_window": {"start": start, "end": end, "records": totals["incident"], "bad": bad_total},
        "normal_window": {"start": normal_start, "end": normal_end, "records": totals["normal"], "bad": normal_bad},
        "short_window": short if retained else None,
        "rows": rows,
    }


def _lead_metric(incident: Incident) -> str | None:
    services, onset, decisions, _ = decision_context(incident)
    finding = incident_finding({"services": services, "decisions": decisions, "onset_minutes": onset})
    return finding.get("lead_metric") if finding else None


def _resolved_by(incident: Incident) -> str | None:
    if incident.status != Incident.Status.RESOLVED:
        return None
    last = (
        IncidentTimelineEvent.objects.filter(incident=incident, event_type__in=("auto_resolved", "status_changed"))
        .order_by("-occurred_at", "-id").first()
    )
    if last is None:
        return None
    return "system" if last.event_type == "auto_resolved" or last.actor == "system" else "person"


def similar_incidents(incident: Incident) -> dict:
    """Earlier incidents in the same environment that started in the same service on the same measurement.

    Matching reads detection decisions and feature windows, which outlive raw telemetry. Without
    a lead measurement, the root service alone decides.
    """

    lead = _lead_metric(incident)
    candidates = (
        Incident.objects.filter(
            workspace=incident.workspace, environment=incident.environment,
            root_service=incident.root_service, started_at__lt=incident.started_at,
        ).exclude(pk=incident.pk).order_by("-started_at", "-id")[:SIMILAR_CANDIDATES]
    )
    matches = []
    for candidate in candidates:
        if lead is not None and _lead_metric(candidate) != lead:
            continue
        end = candidate.resolved_at or candidate.last_seen_at + FEATURE_WINDOW
        matches.append({
            "id": str(candidate.pk), "root_service": candidate.root_service,
            "started_at": candidate.started_at, "resolved_at": candidate.resolved_at,
            "duration_minutes": max(1, round((end - candidate.started_at).total_seconds() / 60)),
            "status": candidate.status, "severity": candidate.severity,
            "resolved_by": _resolved_by(candidate),
        })
        if len(matches) == SIMILAR_LIMIT:
            break
    return {"schema_version": SIMILAR_VERSION, "incident_id": str(incident.pk), "lead_metric": lead, "incidents": matches}
