"""Per-workspace service registry, filled at ingestion. Plans do not limit services."""

from __future__ import annotations

import logging

from django.db import transaction

from ..models import Workspace, WorkspaceService

logger = logging.getLogger(__name__)


def batch_services(metric_events: list[dict], evidence: list[dict] | None = None) -> set[tuple[str, str]]:
    pairs = {(event["context"]["environment"], event["context"]["service"]) for event in metric_events}
    pairs.update((item["environment"], item["service"]) for item in evidence or ())
    return pairs


def register_services(workspace: Workspace, pairs: set[tuple[str, str]]) -> int:
    """Record new (environment, service) pairs for the project's usage list.

    Must run inside the ingest transaction: the workspace row lock serialises
    concurrent batches that see the same new service.
    """

    if not pairs:
        return 0
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("register_services_requires_transaction")
    locked = Workspace.objects.select_for_update().get(pk=workspace.pk)
    known = set(WorkspaceService.objects.filter(workspace=locked).values_list("environment", "service"))
    new = pairs - known
    if not new:
        return 0
    WorkspaceService.objects.bulk_create(
        [WorkspaceService(workspace=locked, environment=environment, service=service) for environment, service in sorted(new)],
        ignore_conflicts=True,
    )
    logger.info("workspace_services_registered workspace=%s added=%s", locked.slug, len(new))
    return len(new)
