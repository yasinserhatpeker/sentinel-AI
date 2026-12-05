"""Projects (workspaces): usage, list, create, rename, reset and ingestion key management."""

import logging

from django.db import transaction
from rest_framework import serializers, status
from rest_framework.exceptions import APIException, NotFound, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from ..access import IsDashboardUser
from ..models import IngestionKey, Workspace, WorkspaceMembership, WorkspaceService
from ..workspace_scope import DEMO_WORKSPACE_SLUG
from ..workspaces import WorkspaceScopedView, memberships_for

FREE_PROJECTS_PER_OWNER = 1


class WorkspaceNameInvalid(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "workspace_name_invalid"
    default_code = "workspace_name_invalid"


class FreeProjectLimit(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "free_project_limit"
    default_code = "free_project_limit"

logger = logging.getLogger(__name__)


def _role(request) -> str:
    """Role in the selected project; group operators in the demo are operators."""

    if request.user.is_superuser:
        return "superuser"
    membership = getattr(request, "membership", None)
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


class ProjectNameSerializer(serializers.Serializer):
    name = serializers.CharField(min_length=1, max_length=96, trim_whitespace=True)


def _project_name(request) -> str:
    serializer = ProjectNameSerializer(data=request.data)
    if not serializer.is_valid():
        raise WorkspaceNameInvalid()
    return serializer.validated_data["name"]


def _require_project_owner(request) -> None:
    """Rename and reset: the owner of the selected project or the superuser; never the demo."""

    _require_key_manager(request)
    if request.workspace.slug == DEMO_WORKSPACE_SLUG:
        raise PermissionDenied("demo_workspace_readonly")


class CurrentWorkspaceView(WorkspaceScopedView):
    permission_classes = [IsDashboardUser]

    def get(self, request):
        return Response({"schema_version": "workspace.v1", **_usage(request.workspace), "role": _role(request)})

    def patch(self, request):
        _require_project_owner(request)
        workspace = request.workspace
        workspace.name = _project_name(request)
        workspace.save(update_fields=("name",))
        logger.info("workspace_renamed workspace=%s user=%s", workspace.slug, request.user.pk)
        return Response({"schema_version": "workspace.v1", **_usage(workspace), "role": _role(request)})


class CurrentWorkspaceResetView(WorkspaceScopedView):
    """Start a project over: revoke its keys and free its service slots; stored data stays."""

    permission_classes = [IsDashboardUser]

    def post(self, request):
        _require_project_owner(request)
        workspace = request.workspace
        with transaction.atomic():
            keys = list(IngestionKey.objects.select_for_update().filter(workspace=workspace, revoked_at__isnull=True))
            for key in keys:
                key.revoke()
            cleared, _ = WorkspaceService.objects.filter(workspace=workspace).delete()
        logger.info("workspace_reset workspace=%s revoked_keys=%s cleared_services=%s user=%s",
                    workspace.slug, len(keys), cleared, request.user.pk)
        return Response({
            "schema_version": "workspace.v1", **_usage(workspace), "role": _role(request),
            "revoked_keys": len(keys), "cleared_services": cleared,
        })


def _summary(workspace: Workspace, role: str, counts: dict) -> dict:
    return {
        "slug": workspace.slug, "name": workspace.name, "plan": workspace.plan,
        "service_limit": workspace.service_limit, "service_count": counts.get(workspace.pk, 0), "role": role,
    }


def _service_counts(workspace_ids=None) -> dict:
    rows = WorkspaceService.objects.all()
    if workspace_ids is not None:
        rows = rows.filter(workspace_id__in=workspace_ids)
    counts: dict = {}
    for item in rows.values_list("workspace_id", flat=True):
        counts[item] = counts.get(item, 0) + 1
    return counts


class WorkspaceListView(APIView):
    """The caller's projects (every project for the superuser) and project creation."""

    permission_classes = [IsDashboardUser]

    def get(self, request):
        if request.user.is_superuser:
            workspaces = list(Workspace.objects.order_by("created_at", "slug"))
            counts = _service_counts()
            results = [_summary(item, "superuser", counts) for item in workspaces]
        else:
            memberships = list(memberships_for(request.user))
            counts = _service_counts([item.workspace_id for item in memberships])
            results = [_summary(item.workspace, item.role, counts) for item in memberships]
        return Response({"schema_version": "workspaces.v2", "results": results})

    def post(self, request):
        name = _project_name(request)
        user = request.user
        from ..auth_views import _unique_workspace_slug

        with transaction.atomic():
            # Lock the owner's memberships so two parallel requests cannot both pass the limit.
            owned = list(
                WorkspaceMembership.objects.select_for_update()
                .filter(user=user, role=WorkspaceMembership.Role.OWNER).select_related("workspace")
            )
            free_owned = sum(1 for item in owned if item.workspace.plan == Workspace.Plan.FREE)
            if not user.is_superuser and free_owned >= FREE_PROJECTS_PER_OWNER:
                raise FreeProjectLimit()
            workspace = Workspace.objects.create(name=name, slug=_unique_workspace_slug(name), plan=Workspace.Plan.FREE)
            WorkspaceMembership.objects.create(user=user, workspace=workspace, role=WorkspaceMembership.Role.OWNER)
        logger.info("workspace_created workspace=%s user=%s", workspace.slug, user.pk)
        role = "superuser" if user.is_superuser else WorkspaceMembership.Role.OWNER
        return Response({"schema_version": "workspace.v1", **_usage(workspace), "role": role}, status=status.HTTP_201_CREATED)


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
