"""Replay the v1 and v2 incident rules over stored decisions of a past period; writes nothing."""

import json
from collections import defaultdict
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from sentinel.incidents.correlation import (
    CORRELATION_WINDOW, FEATURE_WINDOW, _preference, counting_decision, quiet_run_end, related_services,
)
from sentinel.models import DetectionDecision, Workspace
from sentinel.workspaces.scope import DEMO_WORKSPACE_SLUG, use_workspace
from sentinel.workspaces.service_map import dependency_graph


def _replay(anomalous: dict, *, confirm: bool) -> tuple[list[dict], set]:
    """In-memory correlation of anomalous service windows, in time order."""

    graph = dependency_graph()

    incidents: list[dict] = []
    linked: set = set()

    def link(incident, key):
        linked.add(key)
        incident["services"].add(key[1])
        incident["started"] = min(incident["started"], key[2])
        incident["last_seen"] = max(incident["last_seen"], key[2])

    for key in sorted(anomalous, key=lambda item: (item[2], item[0], item[1])):
        if key in linked:
            continue
        environment, service, start = key
        related = [
            incident for incident in incidents
            if incident["environment"] == environment
            and incident["started"] <= start + CORRELATION_WINDOW
            and incident["last_seen"] >= start - CORRELATION_WINDOW
            and any(related_services(service, member, graph) for member in incident["services"])
        ]
        if related:
            link(max(related, key=lambda incident: incident["last_seen"]), key)
            continue
        if confirm:
            neighbours = [(environment, service, start + offset) for offset in (-FEATURE_WINDOW, FEATURE_WINDOW)]
            confirmation = next((item for item in neighbours if item in anomalous and item not in linked), None)
            if confirmation is None:
                continue
            incident = {"environment": environment, "services": set(), "started": start, "last_seen": start}
            link(incident, confirmation)
        else:
            incident = {"environment": environment, "services": set(), "started": start, "last_seen": start}
        link(incident, key)
        incidents.append(incident)
    return incidents, linked


class Command(BaseCommand):
    help = "Compare how many incidents the v1 and v2 correlation rules open and resolve over stored decisions."

    def add_arguments(self, parser):
        parser.add_argument("--hours", type=int, default=24)
        parser.add_argument("--environment", default=None)
        parser.add_argument("--workspace", default=DEMO_WORKSPACE_SLUG)

    def handle(self, *args, hours: int, environment: str | None, workspace: str, **options):
        if not 1 <= hours <= 168:
            raise CommandError("hours must be between 1 and 168")
        scope = Workspace.objects.filter(slug=workspace).first()
        if scope is None:
            raise CommandError("workspace not found")
        end = timezone.now()
        start = end - timedelta(hours=hours)
        with use_workspace(scope):
            report = self.report(start, end, environment)
        report.update({"workspace": workspace, "environment": environment or "all", "hours": hours})
        self.stdout.write(json.dumps(report, indent=2, sort_keys=True))

    def report(self, start, end, environment):
        queryset = DetectionDecision.objects.filter(feature__window_start__gte=start, feature__window_start__lt=end)
        if environment:
            queryset = queryset.filter(environment=environment)
        grouped = defaultdict(list)
        for decision in queryset.select_related("feature").iterator():
            grouped[(decision.environment, decision.service, decision.feature.window_start)].append(decision)

        v1_anomalous = {key: min((item for item in items if item.is_anomaly), key=_preference)
                        for key, items in grouped.items() if any(item.is_anomaly for item in items)}
        counting = {key: chosen for key, items in grouped.items() if (chosen := counting_decision(items)) is not None}
        v2_anomalous = {key: decision for key, decision in counting.items() if decision.is_anomaly}

        v1_incidents, _ = _replay(v1_anomalous, confirm=False)
        v2_incidents, v2_linked = _replay(v2_anomalous, confirm=True)

        by_service = defaultdict(list)
        for (env, service, window), decision in counting.items():
            by_service[(env, service)].append((window, decision))
        for windows in by_service.values():
            windows.sort(key=lambda item: item[0])
        resolved = sum(
            all(quiet_run_end(by_service[(incident["environment"], service)], incident["last_seen"]) for service in incident["services"])
            for incident in v2_incidents
        )
        return {
            "period": {"start": start.isoformat(), "end": end.isoformat()},
            "scored_windows": len(counting),
            "anomalous_windows": {"v1": len(v1_anomalous), "v2": len(v2_anomalous)},
            "ignored_windows": {
                "active_model_precedence": len(set(v1_anomalous) - set(v2_anomalous)),
                "unconfirmed": len(set(v2_anomalous) - v2_linked),
            },
            "incidents_opened": {"v1": len(v1_incidents), "v2": len(v2_incidents)},
            "incidents_resolved": {"v1": 0, "v2": resolved},
            "open_at_end": {"v1": len(v1_incidents), "v2": len(v2_incidents) - resolved},
        }
