"""Django models of the demo app, grouped by domain.

The app label stays `demo`, so table names and migrations do not change.
"""

from .orders import Order
from .workspaces import PLAN_SERVICE_LIMIT, IngestionKey, Workspace, WorkspaceMembership, WorkspaceService, hash_ingestion_secret
from .telemetry import TelemetryEvent, TelemetryAggregate, TelemetryFeature, TechnicalEvidence, DeploymentEvent
from .detection import DetectionDecision, DetectorModel, SequenceJournal
from .incidents import Incident, IncidentMembership, IncidentTimelineEvent, IncidentAnalysis
from .experiments import FaultExperiment, GroundTruthWindow, DetectorEvaluation

__all__ = [
    "Order",
    "PLAN_SERVICE_LIMIT",
    "Workspace",
    "WorkspaceMembership",
    "IngestionKey",
    "WorkspaceService",
    "TelemetryEvent",
    "TelemetryAggregate",
    "TelemetryFeature",
    "TechnicalEvidence",
    "DeploymentEvent",
    "DetectionDecision",
    "DetectorModel",
    "SequenceJournal",
    "Incident",
    "IncidentMembership",
    "IncidentTimelineEvent",
    "IncidentAnalysis",
    "FaultExperiment",
    "GroundTruthWindow",
    "DetectorEvaluation",
]
