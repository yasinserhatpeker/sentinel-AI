"""Request workspace resolution and the scoped base view for dashboard endpoints."""

from __future__ import annotations

import logging

from rest_framework import exceptions
from rest_framework.views import APIView

from .access import OPERATOR_GROUP
from .models import Workspace, WorkspaceMembership
from .workspace_scope import DEMO_WORKSPACE_SLUG, activate, deactivate, demo_workspace

WORKSPACE_HEADER = "HTTP_X_SENTINEL_WORKSPACE"

logger = logging.getLogger(__name__)


class WorkspaceNotFound(exceptions.NotFound):
    default_detail = "workspace_not_found"
    default_code = "workspace_not_found"


def membership_for(user) -> WorkspaceMembership | None:
    if not user or not getattr(user, "is_authenticated", False) or not getattr(user, "pk", None):
        return None
    return WorkspaceMembership.objects.select_related("workspace").filter(user=user).first()


def resolve_workspace(request) -> Workspace:
    """The workspace a dashboard request reads and writes.

    Members always get their own workspace and the selection header is ignored.
    The superuser chooses one by slug and lands on ``demo``. Group operators without
    a membership predate workspaces and stay in ``demo``.
    """

    user = request.user
    if getattr(user, "is_superuser", False):
        slug = (request.META.get(WORKSPACE_HEADER) or DEMO_WORKSPACE_SLUG).strip().lower()
        if slug == DEMO_WORKSPACE_SLUG:
            return demo_workspace()
        workspace = Workspace.objects.filter(slug=slug).first()
        if workspace is None:
            raise WorkspaceNotFound()
        return workspace
    membership = membership_for(user)
    if membership is not None:
        return membership.workspace
    if user.groups.filter(name=OPERATOR_GROUP).exists():
        return demo_workspace()
    raise exceptions.PermissionDenied("workspace_membership_required")


class WorkspaceScopedView(APIView):
    """Activates the request's workspace after authentication and permission checks.

    Every tenant-owned model read or written while the view runs is scoped to it,
    so another workspace's objects are simply not found (404).
    """

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        workspace = resolve_workspace(request)
        request.workspace = workspace
        self._workspace_token = activate(workspace)

    def dispatch(self, request, *args, **kwargs):
        self._workspace_token = None
        try:
            return super().dispatch(request, *args, **kwargs)
        finally:
            if self._workspace_token is not None:
                deactivate(self._workspace_token)
                self._workspace_token = None


def require_demo_workspace(request) -> None:
    """Fault injection is limited to the demo stack."""

    if getattr(request, "workspace", None) is None or request.workspace.slug != DEMO_WORKSPACE_SLUG:
        raise exceptions.PermissionDenied("fault_experiments_demo_only")
