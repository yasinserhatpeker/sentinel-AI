"""Read and export the project's audit trail; account events for the superuser."""

import csv
import io
import json
from datetime import timedelta

from django.http import StreamingHttpResponse
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from ..auth.permissions import SUPERUSER, IsDashboardUser, require, workspace_role
from ..models import AuditEntry, Workspace
from ..workspaces.resolution import WorkspaceScopedView

PAGE_SIZE_MAX = 200
EXPORT_RANGE_MAX = timedelta(days=366)
EXPORT_FIELDS = ("occurred_at", "actor", "action", "target_type", "target_id", "correlation_id", "summary")


class AuditQuerySerializer(serializers.Serializer):
    start = serializers.DateTimeField(required=False)
    end = serializers.DateTimeField(required=False)
    action = serializers.RegexField(r"^[a-z_]+(\.[a-z_]*)?$", max_length=64, required=False)
    actor = serializers.CharField(max_length=150, required=False)
    scope = serializers.ChoiceField(choices=("project", "account"), default="project")
    page = serializers.IntegerField(min_value=1, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=PAGE_SIZE_MAX, default=50)

    def validate(self, attrs):
        if attrs.get("start") and attrs.get("end") and attrs["start"] >= attrs["end"]:
            raise serializers.ValidationError("audit_range_invalid")
        return attrs


class AuditExportSerializer(serializers.Serializer):
    start = serializers.DateTimeField()
    end = serializers.DateTimeField()
    # Not "format": DRF reads that query parameter for content negotiation.
    file_format = serializers.ChoiceField(choices=("csv", "jsonl"), default="csv")

    def validate(self, attrs):
        if attrs["start"] >= attrs["end"] or attrs["end"] - attrs["start"] > EXPORT_RANGE_MAX:
            raise serializers.ValidationError("audit_range_invalid")
        return attrs


def entry_data(entry: AuditEntry) -> dict:
    return {
        "id": str(entry.pk), "occurred_at": entry.occurred_at, "actor": entry.actor_label or None,
        "action": entry.action, "target_type": entry.target_type, "target_id": entry.target_id,
        "correlation_id": entry.correlation_id, "summary": entry.summary,
    }


def _entries(request, data):
    if data["scope"] == "account":
        if workspace_role(request) != SUPERUSER:
            raise PermissionDenied("workspace_role_forbidden")
        entries = AuditEntry.objects.filter(workspace__isnull=True)
    else:
        require(request, "audit.read")
        entries = AuditEntry.objects.filter(workspace=request.workspace)
    if data.get("start"):
        entries = entries.filter(occurred_at__gte=data["start"])
    if data.get("end"):
        entries = entries.filter(occurred_at__lt=data["end"])
    action = data.get("action")
    if action:
        entries = entries.filter(action__startswith=action) if action.endswith(".") else entries.filter(action=action)
    if data.get("actor"):
        entries = entries.filter(actor_label__iexact=data["actor"])
    return entries.order_by("-occurred_at", "-id")


class AuditListView(WorkspaceScopedView):
    permission_classes = [IsDashboardUser]

    def get(self, request):
        serializer = AuditQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        entries = _entries(request, data)
        offset = (data["page"] - 1) * data["page_size"]
        page = list(entries[offset: offset + data["page_size"] + 1])
        return Response({
            "schema_version": "audit.v1", "page": data["page"], "page_size": data["page_size"],
            "has_next": len(page) > data["page_size"], "results": [entry_data(item) for item in page[: data["page_size"]]],
        })


def _safe_cell(value) -> str:
    """Spreadsheet-safe text: a leading formula character is quoted."""

    text = "" if value is None else (json.dumps(value, ensure_ascii=False) if isinstance(value, dict) else str(value))
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def _rows(entries, fmt):
    if fmt == "csv":
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(EXPORT_FIELDS)
        yield buffer.getvalue()
    for entry in entries.iterator(chunk_size=1000):
        data = entry_data(entry)
        data["occurred_at"] = entry.occurred_at.isoformat()
        if fmt == "jsonl":
            yield json.dumps({field: data[field] for field in EXPORT_FIELDS}, ensure_ascii=False) + "\n"
            continue
        buffer = io.StringIO()
        csv.writer(buffer).writerow([_safe_cell(data[field]) for field in EXPORT_FIELDS])
        yield buffer.getvalue()


class AuditExportView(WorkspaceScopedView):
    """CSV or JSON Lines for a time range; owners of `enterprise` projects (and the superuser)."""

    permission_classes = [IsDashboardUser]

    def get(self, request):
        require(request, "audit.export")
        if workspace_role(request) != SUPERUSER and request.workspace.plan != Workspace.Plan.ENTERPRISE:
            raise PermissionDenied("plan_feature_unavailable")
        serializer = AuditExportSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        entries = AuditEntry.objects.filter(
            workspace=request.workspace, occurred_at__gte=data["start"], occurred_at__lt=data["end"],
        ).order_by("occurred_at", "id")
        fmt = data["file_format"]
        response = StreamingHttpResponse(_rows(entries, fmt), content_type="text/csv; charset=utf-8" if fmt == "csv" else "application/x-ndjson")
        stamp = timezone.now().strftime("%Y%m%d")
        response["Content-Disposition"] = f'attachment; filename="audit-{request.workspace.slug}-{stamp}.{fmt}"'
        response["Cache-Control"] = "no-store"
        return response
