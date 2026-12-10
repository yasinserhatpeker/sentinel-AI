"""Row-level workspace scope for every tenant-owned model.

A request or task activates one workspace with ``use_workspace``. While it is active,
the default manager of every tenant-owned model filters on it and new rows are
written into it. Outside an explicit scope (management commands, local tooling,
tests) the scope is the ``demo`` workspace, so code that forgets to choose one can
only ever see or write demo data and never mixes tenants.

``all_workspaces`` is the explicit, unscoped manager for the few cross-workspace
operations (backfill, per-workspace task loops).
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar

from django.db import models

DEMO_WORKSPACE_SLUG = "demo"

_active_workspace: ContextVar[object | None] = ContextVar("sentinel_workspace", default=None)


def demo_workspace():
    from ..models.workspaces import Workspace

    workspace, _ = Workspace.objects.get_or_create(
        slug=DEMO_WORKSPACE_SLUG, defaults={"name": "Demo", "plan": Workspace.Plan.ENTERPRISE},
    )
    return workspace


def active_workspace():
    """The explicitly activated workspace, or None when the demo default applies."""

    return _active_workspace.get()


def current_workspace_id():
    workspace = _active_workspace.get()
    return workspace.pk if workspace is not None else demo_workspace().pk


def activate(workspace):
    return _active_workspace.set(workspace)


def deactivate(token) -> None:
    _active_workspace.reset(token)


@contextmanager
def use_workspace(workspace):
    token = activate(workspace)
    try:
        yield workspace
    finally:
        deactivate(token)


class WorkspaceQuerySet(models.QuerySet):
    def bulk_create(self, objs, *args, **kwargs):
        objs = list(objs)
        missing = [obj for obj in objs if obj.workspace_id is None]
        if missing:
            workspace_id = current_workspace_id()
            for obj in missing:
                obj.workspace_id = workspace_id
        return super().bulk_create(objs, *args, **kwargs)


class WorkspaceManager(models.Manager.from_queryset(WorkspaceQuerySet)):
    """Default manager: always filtered on the active (or demo) workspace."""

    def get_queryset(self):
        queryset = super().get_queryset()
        workspace = _active_workspace.get()
        if workspace is not None:
            return queryset.filter(workspace_id=workspace.pk)
        return queryset.filter(workspace__slug=DEMO_WORKSPACE_SLUG)


class WorkspaceOwned(models.Model):
    """Abstract base for tenant-owned rows. The workspace is never taken from a payload."""

    workspace = models.ForeignKey(
        "sentinel.Workspace", on_delete=models.PROTECT, null=True, blank=True, related_name="+", db_index=True,
    )

    objects = WorkspaceManager()
    all_workspaces = models.Manager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if self.workspace_id is None:
            self.workspace_id = current_workspace_id()
        super().save(*args, **kwargs)
