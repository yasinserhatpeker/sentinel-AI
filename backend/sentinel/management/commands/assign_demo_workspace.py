"""Attach pre-workspace rows to the demo workspace. Safe to run any number of times."""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from sentinel.auth.permissions import OPERATOR_GROUP
from sentinel.models import (
    DetectionDecision,
    DetectorEvaluation,
    DetectorModel,
    FaultExperiment,
    GroundTruthWindow,
    Incident,
    SequenceJournal,
    TechnicalEvidence,
    TelemetryAggregate,
    TelemetryEvent,
    TelemetryFeature,
    WorkspaceMembership,
    WorkspaceService,
)
from sentinel.workspaces.scope import demo_workspace

TENANT_MODELS = (
    TelemetryEvent, TelemetryAggregate, TelemetryFeature, TechnicalEvidence,
    DetectionDecision, DetectorModel, SequenceJournal, Incident,
    FaultExperiment, GroundTruthWindow, DetectorEvaluation,
)


class Command(BaseCommand):
    help = "Assign rows without a workspace, operator members and seen services to the demo workspace."

    def handle(self, *args, **options):
        workspace = demo_workspace()
        for model in TENANT_MODELS:
            with transaction.atomic():
                updated = model.all_workspaces.filter(workspace__isnull=True).update(workspace=workspace)
            self.stdout.write(f"{model.__name__}: {updated} rows assigned")

        members = 0
        for user in get_user_model().objects.filter(groups__name=OPERATOR_GROUP, is_superuser=False).distinct():
            # Only operators without any project join the demo; a member of other projects keeps them.
            if WorkspaceMembership.objects.filter(user=user).exclude(workspace=workspace).exists():
                continue
            _, created = WorkspaceMembership.objects.get_or_create(
                user=user, workspace=workspace, defaults={"role": WorkspaceMembership.Role.OPERATOR},
            )
            members += int(created)
        self.stdout.write(f"Operator memberships created: {members}")

        pairs = set(
            TelemetryAggregate.all_workspaces.filter(workspace=workspace)
            .values_list("environment", "service").distinct()
        )
        services = WorkspaceService.objects.bulk_create(
            [WorkspaceService(workspace=workspace, environment=env, service=service) for env, service in sorted(pairs)],
            ignore_conflicts=True,
        )
        self.stdout.write(f"Demo services registered: {len(pairs)} seen, {len(services)} written")
