"""Django models of the sentinel app, grouped by domain.

Tables are named `sentinel_<model>`. Databases created under the old `demo` label are
moved over by the `rename_demo_app` command (see `entrypoint.sh`).
"""

from .orders import Order
from .workspaces import AUDIT_RETENTION_RANGE, PLAN_PROJECT_LIMIT, PLAN_RANK, IngestionKey, Workspace, WorkspaceInvitation, WorkspaceMembership, WorkspaceService, hash_ingestion_secret, hash_invitation_token
from .audit import AuditEntry
from .telemetry import TelemetryEvent, TelemetryAggregate, TelemetryFeature, TechnicalEvidence, DeploymentEvent
from .detection import DetectionDecision, DetectorModel, SequenceJournal
from .incidents import Incident, IncidentMembership, IncidentTimelineEvent, IncidentAnalysis
from .experiments import FaultExperiment, GroundTruthWindow, DetectorEvaluation

__all__ = [
    "Order",
    "Workspace",
    "WorkspaceMembership",
    "WorkspaceInvitation",
    "AuditEntry",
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
