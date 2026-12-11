"""Controlled fault experiments."""

from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response

from ..faults.targets import target_list
from ..workspaces.scope import DEMO_WORKSPACE_SLUG
from ..workspaces.resolution import WorkspaceScopedView, require_demo_workspace

from .. import audit
from ..faults.orchestration import complete_expired_recoveries, repeat_experiment, start_experiment, stop_experiment
from ..models import FaultExperiment
from ..serializers.common import BoundedAnalysisQuerySerializer, LocalEnvironmentSerializer
from ..serializers.faults import FaultExperimentCreateSerializer
from .common import IsSuperUser, _experiment_data


class FaultExperimentListCreateView(WorkspaceScopedView):
    permission_classes = [IsSuperUser]

    def get(self, request):
        serializer = BoundedAnalysisQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        scope = serializer.validated_data
        if request.workspace.slug != DEMO_WORKSPACE_SLUG:
            return Response({"schema_version": "fault-experiments.v1", "results": []})
        complete_expired_recoveries(environment=scope["environment"], service=scope["service"])
        experiments = FaultExperiment.objects.filter(environment=scope["environment"], service=scope["service"], created_at__gte=scope["start"], created_at__lt=scope["end"]).select_related("created_by", "repeated_from").order_by("-created_at")[:scope["limit"]]
        return Response({"schema_version": "fault-experiments.v1", "results": [_experiment_data(item) for item in experiments]})

    def post(self, request):
        require_demo_workspace(request)
        serializer = FaultExperimentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            experiment = start_experiment(actor=request.user, service=data["service"], fault_type=data["fault_type"], duration_seconds=data["duration_seconds"], parameters=data["parameters"], seed=data["seed"])
        except PermissionError as error:
            raise PermissionDenied(str(error)) from error
        except ValueError as error:
            raise ValidationError(str(error)) from error
        # The experiment has started (with side effects outside the database); record it right after.
        audit.record("fault.started", actor=request.user, workspace=request.workspace, target=experiment,
                     summary={"service": experiment.service, "fault_type": experiment.fault_type, "duration_seconds": experiment.duration_seconds})
        return Response({"schema_version": "fault-experiments.v1", "experiment": _experiment_data(experiment)}, status=status.HTTP_201_CREATED)


class FaultExperimentActionView(WorkspaceScopedView):
    permission_classes = [IsSuperUser]
    action = ""

    def post(self, request, experiment_id):
        require_demo_workspace(request)
        serializer = LocalEnvironmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            experiment = FaultExperiment.objects.get(pk=experiment_id, environment=serializer.validated_data["environment"])
        except FaultExperiment.DoesNotExist as error:
            raise NotFound("fault_experiment_not_found") from error
        try:
            result = stop_experiment(experiment) if self.action == "stop" else repeat_experiment(experiment, actor=request.user)
        except (ValueError, RuntimeError) as error:
            raise ValidationError(str(error)) from error
        audit.record("fault.stopped" if self.action == "stop" else "fault.repeated", actor=request.user,
                     workspace=request.workspace, target=result, summary={"service": result.service, "fault_type": result.fault_type})
        return Response({"schema_version": "fault-experiments.v1", "experiment": _experiment_data(result)})


class FaultExperimentStopView(FaultExperimentActionView):
    action = "stop"


class FaultExperimentRepeatView(FaultExperimentActionView):
    action = "repeat"


class FaultTargetListView(WorkspaceScopedView):
    """The demo system's declared fault targets: which services accept which faults."""

    permission_classes = [IsSuperUser]

    def get(self, request):
        if request.workspace.slug != DEMO_WORKSPACE_SLUG:
            return Response({"schema_version": "fault-targets.v1", "targets": []})
        return Response({"schema_version": "fault-targets.v1", "targets": target_list()})
