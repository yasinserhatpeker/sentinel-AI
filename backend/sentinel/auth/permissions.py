"""Explicit local dashboard roles; group membership is assigned by an administrator."""

from rest_framework import permissions
from rest_framework.exceptions import PermissionDenied

from .machine_auth import OTLP_COLLECTOR_PRINCIPAL, WORKSPACE_KEY_PRINCIPAL, DemoServicePrincipal

OPERATOR_GROUP = "sentinel-operator"


def dashboard_role(user) -> str | None:
    if not user or not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", False):
        return None
    if getattr(user, "is_superuser", False):
        return "developer"
    if user.groups.filter(name=OPERATOR_GROUP).exists():
        return "operator"
    from ..models import WorkspaceMembership

    if WorkspaceMembership.objects.filter(user=user).exists():
        return "operator"
    return None


class IsDashboardUser(permissions.BasePermission):
    def has_permission(self, request, view):
        return dashboard_role(request.user) is not None


class IsDeveloperOrMachine(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(
            isinstance(user, DemoServicePrincipal)
            or dashboard_role(user) == "developer"
        )


class IsOtlpCollector(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return isinstance(user, DemoServicePrincipal) and user.name in (OTLP_COLLECTOR_PRINCIPAL, WORKSPACE_KEY_PRINCIPAL)


# Per-project rights. One table, enforced on the server and sent to the dashboard, so a right
# is defined in one place only. The superuser passes every action.
OWNER, ADMIN, OPERATOR, VIEWER = "owner", "admin", "operator", "viewer"
SUPERUSER = "superuser"
ACTIONS: dict[str, frozenset[str]] = {
    "incident.change_status": frozenset({OWNER, ADMIN, OPERATOR}),
    "incident.request_analysis": frozenset({OWNER, ADMIN, OPERATOR}),
    "key.manage": frozenset({OWNER, ADMIN}),
    "member.manage": frozenset({OWNER, ADMIN}),
    "workspace.rename": frozenset({OWNER, ADMIN}),
    "workspace.reset": frozenset({OWNER}),
    "audit.read": frozenset({OWNER, ADMIN}),
    "audit.export": frozenset({OWNER}),
    "audit.set_retention": frozenset({OWNER}),
    "service_map.manage": frozenset({OWNER, ADMIN}),
    "notifications.manage": frozenset({OWNER, ADMIN}),
    "sso.manage": frozenset({OWNER}),
}


def workspace_role(request) -> str | None:
    """The caller's role in the request's project.

    The superuser is ``superuser``; a member has their membership role; a group operator
    without a membership (the demo's legacy path) is ``operator``.
    """

    user = getattr(request, "user", None)
    if dashboard_role(user) is None:
        return None
    if getattr(user, "is_superuser", False):
        return SUPERUSER
    membership = getattr(request, "membership", None)
    return membership.role if membership is not None else OPERATOR


def allowed(role: str | None, action: str) -> bool:
    if action not in ACTIONS:
        raise KeyError(action)
    return role == SUPERUSER or (role is not None and role in ACTIONS[action])


def permissions_for(request) -> list[str]:
    role = workspace_role(request)
    return sorted(action for action in ACTIONS if allowed(role, action))


def require(request, action: str) -> None:
    """Raise 403 ``workspace_role_forbidden`` unless the caller's role may take ``action``."""

    if not allowed(workspace_role(request), action):
        raise PermissionDenied("workspace_role_forbidden")
