"""Request workspace resolution and the scoped base view for dashboard endpoints."""

from __future__ import annotations

import logging

from rest_framework import exceptions
from rest_framework.views import APIView

from ..auth.permissions import OPERATOR_GROUP
from ..models import Workspace, WorkspaceMembership
from .scope import DEMO_WORKSPACE_SLUG, activate, deactivate, demo_workspace

WORKSPACE_HEADER = "HTTP_X_SENTINEL_WORKSPACE"

logger = logging.getLogger(__name__)


class WorkspaceNotFound(exceptions.NotFound):
    default_detail = "workspace_not_found"
    default_code = "workspace_not_found"


def memberships_for(user):
    """The user's project memberships, oldest first; empty for anonymous users."""

    if not user or not getattr(user, "is_authenticated", False) or not getattr(user, "pk", None):
        return WorkspaceMembership.objects.none()
    return WorkspaceMembership.objects.select_related("workspace").filter(user=user).order_by("created_at", "id")


def membership_for(user, workspace: Workspace | None = None) -> WorkspaceMembership | None:
    """The membership for ``workspace``, or the user's first one when none is given."""

    memberships = memberships_for(user)
    if workspace is not None:
        memberships = memberships.filter(workspace=workspace)
    return memberships.first()


def _requested_slug(request) -> str:
    return (request.META.get(WORKSPACE_HEADER) or "").strip().lower()


def sso_blocks(request, workspace: Workspace) -> bool:
    """A project that requires SSO opens only for an SSO session made for it (spec oidc-single-sign-on).

    The superuser and the owner who turned the rule on (break-glass) are not blocked.
    """

    from ..models import IdentityProvider

    user = request.user
    if getattr(user, "is_superuser", False):
        return False
    provider = IdentityProvider.objects.filter(workspace=workspace, require_sso=True).only("break_glass_user_id").first()
    if provider is None or provider.break_glass_user_id == getattr(user, "pk", None):
        return False
    token = getattr(request, "auth", None)
    claims = token if hasattr(token, "get") else {}
    return not (claims.get("auth_method") == "sso" and claims.get("sso_workspace") == str(workspace.pk))


def resolve_workspace(request) -> Workspace:
    """The workspace a dashboard request reads and writes.

    The superuser chooses any workspace by slug and lands on ``demo``. A member chooses one
    of their own projects by slug and lands on their first one; a slug outside their
    memberships is not found, exactly like a slug that does not exist. Group operators
    without a membership predate workspaces and stay in ``demo``.
    """

    user = request.user
    slug = _requested_slug(request)
    request.membership = None
    if getattr(user, "is_superuser", False):
        if not slug or slug == DEMO_WORKSPACE_SLUG:
            return demo_workspace()
        workspace = Workspace.objects.filter(slug=slug).first()
        if workspace is None:
            raise WorkspaceNotFound()
        return workspace
    memberships = memberships_for(user)
    if slug:
        membership = memberships.filter(workspace__slug=slug).first()
        if membership is not None and sso_blocks(request, membership.workspace):
            raise WorkspaceNotFound()  # Same answer as a project the user is not in.
    else:
        membership = next((item for item in memberships if not sso_blocks(request, item.workspace)), None)
    if membership is not None:
        request.membership = membership
        return membership.workspace
    legacy_operator = not memberships.exists() and user.groups.filter(name=OPERATOR_GROUP).exists()
    if legacy_operator and slug in ("", DEMO_WORKSPACE_SLUG):
        return demo_workspace()
    if slug:
        raise WorkspaceNotFound()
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
