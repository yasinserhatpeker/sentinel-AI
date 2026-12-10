"""Projects (workspaces): usage, list, create, rename, reset and ingestion key management."""

import logging

from django.db import transaction
from rest_framework import serializers, status
from rest_framework.exceptions import APIException, NotFound, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from ..auth.permissions import IsDashboardUser
from ..models import PLAN_PROJECT_LIMIT, PLAN_RANK, IngestionKey, Workspace, WorkspaceMembership, WorkspaceService
from ..workspaces.scope import DEMO_WORKSPACE_SLUG
from ..workspaces.resolution import WorkspaceScopedView, memberships_for

class WorkspaceNameInvalid(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "workspace_name_invalid"
    default_code = "workspace_name_invalid"


class ProjectLimitReached(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "project_limit_reached"
    default_code = "project_limit_reached"


def account_plan(owned) -> str:
    """The account's plan: the highest plan among the projects it owns, free without any."""

    return max((item.workspace.plan for item in owned), key=lambda plan: PLAN_RANK[plan], default=Workspace.Plan.FREE)


def account_summary(owned, *, superuser: bool = False) -> dict:
    if superuser:
        return {"plan": Workspace.Plan.ENTERPRISE, "project_count": len(owned), "project_limit": None}
    plan = account_plan(owned)
    return {"plan": plan, "project_count": len(owned), "project_limit": PLAN_PROJECT_LIMIT[plan]}


def _owned(user, *, lock: bool = False) -> list:
    rows = WorkspaceMembership.objects.filter(user=user, role=WorkspaceMembership.Role.OWNER).select_related("workspace")
    return list(rows.select_for_update() if lock else rows)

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
        # Plans no longer limit services; the field stays null for the workspace.v1 contract.
        "service_limit": None, "service_count": len(services),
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
        "service_limit": None, "service_count": counts.get(workspace.pk, 0), "role": role,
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
        account = account_summary(_owned(request.user), superuser=request.user.is_superuser)
        return Response({"schema_version": "workspaces.v2", "results": results, "account": account})

    def post(self, request):
        name = _project_name(request)
        user = request.user
        from .auth import _unique_workspace_slug

        with transaction.atomic():
            # Lock the owner's memberships so two parallel requests cannot both pass the limit.
            owned = _owned(user, lock=True)
            account = account_summary(owned, superuser=user.is_superuser)
            limit = account["project_limit"]
            if limit is not None and len(owned) >= limit:
                raise ProjectLimitReached()
            # The superuser's own test projects start free; a customer's follow the account plan.
            plan = Workspace.Plan.FREE if user.is_superuser else account["plan"]
            workspace = Workspace.objects.create(name=name, slug=_unique_workspace_slug(name), plan=plan)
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
