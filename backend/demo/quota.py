"""Per-workspace service registry and the plan's service limit, enforced at ingestion."""

from __future__ import annotations

import logging

from django.db import transaction

from .models import Workspace, WorkspaceService

logger = logging.getLogger(__name__)


class ServiceLimitReached(Exception):
    code = "workspace_service_limit_reached"

    def __init__(self, limit: int, known: int, requested: int) -> None:
        super().__init__(self.code)
        self.limit, self.known, self.requested = limit, known, requested


def batch_services(metric_events: list[dict], evidence: list[dict] | None = None) -> set[tuple[str, str]]:
    pairs = {(event["context"]["environment"], event["context"]["service"]) for event in metric_events}
    pairs.update((item["environment"], item["service"]) for item in evidence or ())
    return pairs


def register_services(workspace: Workspace, pairs: set[tuple[str, str]]) -> int:
    """Record new (environment, service) pairs, or refuse the whole batch over the limit.

    Must run inside the ingest transaction: the workspace row lock serialises
    concurrent batches, so two batches cannot both take the last free slot, and a
    refusal rolls back everything the batch stored.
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
    limit = locked.service_limit
    if limit is not None and len(known) + len(new) > limit:
        logger.info(
            "workspace_service_limit_reached workspace=%s limit=%s known=%s requested=%s",
            locked.slug, limit, len(known), len(new),
        )
        raise ServiceLimitReached(limit, len(known), len(new))
    WorkspaceService.objects.bulk_create(
        [WorkspaceService(workspace=locked, environment=environment, service=service) for environment, service in sorted(new)],
        ignore_conflicts=True,
    )
    logger.info("workspace_services_registered workspace=%s added=%s", locked.slug, len(new))
    return len(new)
