"""Explicit local dashboard roles; group membership is assigned by an administrator."""

from rest_framework import permissions

from .machine_authentication import OTLP_COLLECTOR_PRINCIPAL, WORKSPACE_KEY_PRINCIPAL, DemoServicePrincipal

OPERATOR_GROUP = "sentinel-operator"


def dashboard_role(user) -> str | None:
    if not user or not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", False):
        return None
    if getattr(user, "is_superuser", False):
        return "developer"
    if user.groups.filter(name=OPERATOR_GROUP).exists():
        return "operator"
    from .models import WorkspaceMembership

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
