"""Workspace usage, superuser workspace list and ingestion key management."""

import logging

from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from ..access import IsDashboardUser
from ..models import IngestionKey, Workspace, WorkspaceMembership, WorkspaceService
from ..workspace_scope import DEMO_WORKSPACE_SLUG
from ..workspaces import WorkspaceScopedView, membership_for
from .common import IsSuperUser

logger = logging.getLogger(__name__)


def _role(request) -> str:
    if request.user.is_superuser:
        return "superuser"
    membership = membership_for(request.user)
    return membership.role if membership is not None else WorkspaceMembership.Role.OPERATOR


def _usage(workspace: Workspace) -> dict:
    services = list(WorkspaceService.objects.filter(workspace=workspace).order_by("first_seen_at", "service"))
    environments = sorted({item.environment for item in services})
    if workspace.slug == DEMO_WORKSPACE_SLUG:
        default_environment = "local"
    else:
        default_environment = services[-1].environment if services else None
    return {
        "slug": workspace.slug, "name": workspace.name, "plan": workspace.plan,
        "service_limit": workspace.service_limit, "service_count": len(services),
        "services": [
            {"environment": item.environment, "service": item.service, "first_seen_at": item.first_seen_at}
            for item in services
        ],
        "environments": environments, "default_environment": default_environment,
        "is_demo": workspace.slug == DEMO_WORKSPACE_SLUG,
    }


def _key_data(key: IngestionKey) -> dict:
    return {
        "id": str(key.pk), "prefix": key.prefix, "label": key.label, "created_at": key.created_at,
        "last_used_at": key.last_used_at, "revoked_at": key.revoked_at, "active": key.is_active,
    }


class CurrentWorkspaceView(WorkspaceScopedView):
    permission_classes = [IsDashboardUser]

    def get(self, request):
        return Response({"schema_version": "workspace.v1", **_usage(request.workspace), "role": _role(request)})


class WorkspaceListView(APIView):
    permission_classes = [IsSuperUser]

    def get(self, request):
        workspaces = Workspace.objects.order_by("created_at", "slug")
        counts = {}
        for item in WorkspaceService.objects.values_list("workspace_id", flat=True):
            counts[item] = counts.get(item, 0) + 1
        return Response({"schema_version": "workspaces.v1", "results": [
            {"slug": item.slug, "name": item.name, "plan": item.plan, "service_limit": item.service_limit,
             "service_count": counts.get(item.pk, 0)}
            for item in workspaces
        ]})


class IngestionKeyCreateSerializer(serializers.Serializer):
    label = serializers.CharField(max_length=64, required=False, allow_blank=True, trim_whitespace=True)


def _require_key_manager(request) -> None:
    if _role(request) not in ("superuser", WorkspaceMembership.Role.OWNER):
        raise PermissionDenied("workspace_owner_required")


class IngestionKeyListCreateView(WorkspaceScopedView):
    permission_classes = [IsDashboardUser]

    def get(self, request):
        keys = IngestionKey.objects.filter(workspace=request.workspace)
        return Response({"schema_version": "ingestion-keys.v1", "results": [_key_data(key) for key in keys]})

    def post(self, request):
        _require_key_manager(request)
        serializer = IngestionKeyCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        key, token = IngestionKey.issue(
            request.workspace, label=serializer.validated_data.get("label", ""), created_by=request.user,
        )
        logger.info("ingestion_key_created workspace=%s prefix=%s user=%s", request.workspace.slug, key.prefix, request.user.pk)
        response = Response(
            {"schema_version": "ingestion-keys.v1", "key": _key_data(key), "token": token},
            status=status.HTTP_201_CREATED,
        )
        response["Cache-Control"] = "no-store"
        return response


class IngestionKeyRevokeView(WorkspaceScopedView):
    permission_classes = [IsDashboardUser]

    def post(self, request, key_id):
        _require_key_manager(request)
        key = IngestionKey.objects.filter(workspace=request.workspace, pk=key_id).first()
        if key is None:
            raise NotFound("ingestion_key_not_found")
        key.revoke()
        logger.info("ingestion_key_revoked workspace=%s prefix=%s user=%s", request.workspace.slug, key.prefix, request.user.pk)
        return Response({"schema_version": "ingestion-keys.v1", "key": _key_data(key)})
