"""Incident list, detail, status changes and advisory analysis."""

import logging
import time

from django.db import transaction
from django.db.models import Case, IntegerField, OuterRef, Q, Subquery, Value, When
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response

from ..workspaces.resolution import WorkspaceScopedView

from .. import audit
from ..auth.permissions import IsDashboardUser, require
from ..models import Incident, IncidentAnalysis, IncidentTimelineEvent
from ..incidents.correlation import transition_incident
from ..incidents.analysis import analysis_language, analysis_outdated, build_incident_context, llm_enabled, restore_aliases
from ..incidents.comparison import incident_difference, similar_incidents
from ..incidents.root_cause_engine import incident_finding
from ..serializers.incidents import (
    IncidentActionSerializer,
    IncidentQuerySerializer,
    IncidentStatusSerializer,
)


def _incident_data(incident: Incident, *, detail: bool = False, language: str = "tr") -> dict:
    memberships = list(incident.memberships.select_related("decision__feature").order_by("decision__feature__window_start", "decision_id")[:100])
    services = sorted({member.decision.service for member in memberships})
    data = {
        "id": str(incident.pk), "environment": incident.environment,
        "root_service": incident.root_service, "services": services,
        "status": incident.status, "severity": incident.severity,
        "started_at": incident.started_at, "last_seen_at": incident.last_seen_at,
        "resolved_at": incident.resolved_at, "correlation_version": incident.correlation_version,
        "anomaly_count": incident.memberships.count(),
        # Additive: who is handling it (spec dashboard-saved-views-and-ownership).
        "owner": {"id": incident.owner.pk, "name": incident.owner.get_full_name() or incident.owner.get_username()} if incident.owner_id else None,
    }
    if not detail:
        # Additive list field: latest analysis status, annotated by IncidentListView.
        data["analysis_status"] = getattr(incident, "latest_analysis_status", None)
    if detail:
        data["anomalies"] = [
            {"decision_id": str(member.decision_id), "service": member.decision.service,
             "window_start": member.decision.feature.window_start,
             "severity": member.decision.severity, "detector_type": member.decision.detector_type,
             "correlation_reason": member.correlation_reason}
            for member in memberships
        ]
        data["timeline"] = [
            {"event_type": event.event_type, "occurred_at": event.occurred_at,
             "actor": event.actor, "decision_id": str(event.decision_id) if event.decision_id else None,
             "details": event.details}
            for event in incident.timeline.all().order_by("occurred_at", "id")[:100]
        ]
        data["context"] = build_incident_context(incident)
        # Additive: the built-in finding, computed on read with no external call.
        data["finding"] = incident_finding(data["context"], language)
        data["analysis_enabled"] = llm_enabled()
        # A suggestion is shown only in the reader's language. Rows written before the
        # language was recorded are Turkish. An incident holds a handful of analyses.
        analyses = list(incident.analyses.order_by("-created_at", "-id")[:50])
        analysis = next((row for row in analyses if analysis_language(row) == language), None)
        data["analysis_languages"] = sorted({analysis_language(row) for row in analyses if row.status == IncidentAnalysis.Status.COMPLETE})
        data["analysis"] = {
            "id": str(analysis.pk), "status": analysis.status, "language": language,
            "provider_model": analysis.provider_model or None,
            "result": restore_aliases(analysis.result, analysis.context or {}) if analysis.status == IncidentAnalysis.Status.COMPLETE else None,
            "failure_code": analysis.failure_code or None,
            "created_at": analysis.created_at, "completed_at": analysis.completed_at,
            # Additive: the incident grew after this suggestion was written.
            "outdated": analysis.status == IncidentAnalysis.Status.COMPLETE and analysis_outdated(analysis, incident),
        } if analysis else None
    return data


class IncidentListView(WorkspaceScopedView):
    permission_classes = [IsDashboardUser]

    def get(self, request):
        serializer = IncidentQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        scope = serializer.validated_data
        incidents = Incident.objects.filter(
            environment=scope["environment"], started_at__lt=scope["end"],
        ).filter(
            Q(status__in=(Incident.Status.OPEN, Incident.Status.INVESTIGATING))
            | Q(last_seen_at__gte=scope["start"]),
        )
        if scope["service"] != "*":
            incidents = incidents.filter(memberships__decision__service=scope["service"])
        if scope["owner"] == "me":
            incidents = incidents.filter(owner=request.user)
        elif scope["owner"] == "none":
            incidents = incidents.filter(owner__isnull=True)
        incidents = incidents.select_related("owner").annotate(priority=Case(
            When(status=Incident.Status.OPEN, then=Value(0)),
            When(status=Incident.Status.INVESTIGATING, then=Value(1)),
            default=Value(2), output_field=IntegerField(),
        ), latest_analysis_status=Subquery(
            IncidentAnalysis.objects.filter(incident=OuterRef("pk")).order_by("-created_at", "-id").values("status")[:1],
        )).distinct().order_by("priority", "-last_seen_at", "id")[:scope["limit"]]
        return Response({"schema_version": "incidents.v1", "results": [_incident_data(item) for item in incidents]})


class IncidentScopedView(WorkspaceScopedView):
    permission_classes = [IsDashboardUser]

    def scoped_incident(self, request, incident_id, *, body=False):
        serializer = IncidentActionSerializer(data=request.data if body else request.query_params)
        serializer.is_valid(raise_exception=True)
        scope = serializer.validated_data
        self.language = scope["language"]
        incidents = Incident.objects.filter(pk=incident_id, environment=scope["environment"])
        if scope["service"] != "*":
            incidents = incidents.filter(memberships__decision__service=scope["service"])
        incident = incidents.distinct().first()
        if incident is None:
            raise NotFound("incident_not_found")
        return incident


class IncidentDetailView(IncidentScopedView):
    def get(self, request, incident_id):
        incident = self.scoped_incident(request, incident_id)
        return Response({"schema_version": "incidents.v1", "incident": _incident_data(incident, detail=True, language=self.language)})


logger = logging.getLogger(__name__)


class IncidentDifferenceView(IncidentScopedView):
    """What the incident's bad records have more of than before it (incident-difference.v1)."""

    def get(self, request, incident_id):
        incident = self.scoped_incident(request, incident_id)
        started = time.monotonic()
        data = incident_difference(incident)
        logger.info("incident_difference_read", extra={"incident": str(incident.pk), "rows": len(data["rows"]), "ms": round((time.monotonic() - started) * 1000)})
        return Response(data)


class IncidentSimilarView(IncidentScopedView):
    """Earlier incidents of the same kind and how they ended (incident-similar.v1)."""

    def get(self, request, incident_id):
        incident = self.scoped_incident(request, incident_id)
        started = time.monotonic()
        data = similar_incidents(incident)
        logger.info("incident_similar_read", extra={"incident": str(incident.pk), "rows": len(data["incidents"]), "ms": round((time.monotonic() - started) * 1000)})
        return Response(data)


class IncidentStatusView(IncidentScopedView):
    def post(self, request, incident_id):
        require(request, "incident.change_status")
        serializer = IncidentStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        incident = self.scoped_incident(request, incident_id, body=True)
        try:
            with transaction.atomic():
                incident = transition_incident(incident, serializer.validated_data["status"], str(request.user.pk))
                change = IncidentTimelineEvent.objects.filter(incident=incident, event_type="status_changed").order_by("-occurred_at").first()
                audit.record("incident.status_changed", actor=request.user, workspace=request.workspace, target=incident,
                             summary={"from": change.details.get("from"), "to": incident.status})
        except ValueError as error:
            raise ValidationError(str(error)) from error
        return Response({"schema_version": "incidents.v1", "incident": _incident_data(incident, detail=True, language=self.language)})


class IncidentAnalyzeView(IncidentScopedView):
    def post(self, request, incident_id):
        require(request, "incident.request_analysis")
        incident = self.scoped_incident(request, incident_id, body=True)
        if not llm_enabled():
            raise PermissionDenied("analysis_external_disabled")
        if not build_incident_context(incident)["evidence_ids"]:
            raise ValidationError("incident_evidence_unavailable")
        # The language rides in the context JSON; complete_analysis keeps it there.
        with transaction.atomic():
            analysis = IncidentAnalysis.objects.create(incident=incident, requested_by=request.user, context={"language": self.language})
            audit.record("incident.analysis_requested", actor=request.user, workspace=request.workspace, target=incident,
                         summary={"language": self.language})
        from ..tasks import analyze_incident_root_cause
        transaction.on_commit(lambda: analyze_incident_root_cause.delay(str(analysis.pk)))
        return Response({"schema_version": "incident-analysis.v1", "analysis_id": str(analysis.pk), "status": "pending", "language": self.language}, status=status.HTTP_202_ACCEPTED)
