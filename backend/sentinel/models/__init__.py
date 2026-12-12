"""Django models of the sentinel app, grouped by domain.

Tables are named `sentinel_<model>`. Databases created under the old `demo` label are
moved over by the `rename_demo_app` command (see `entrypoint.sh`).
"""

from .workspaces import AUDIT_RETENTION_RANGE, PLAN_PROJECT_LIMIT, PLAN_RANK, SERVICE_MAP_LIMITS, IngestionKey, ServiceMapEntry, Workspace, WorkspaceInvitation, WorkspaceMembership, WorkspaceService, hash_ingestion_secret, hash_invitation_token
from .audit import AuditEntry
from .telemetry import TelemetryEvent, TelemetryAggregate, TelemetryFeature, TechnicalEvidence, DeploymentEvent
from .detection import DetectionDecision, DetectorModel, SequenceJournal
from .incidents import Incident, IncidentMembership, IncidentTimelineEvent, IncidentAnalysis
from .experiments import FaultExperiment, FaultTarget, GroundTruthWindow, DetectorEvaluation
from .identity import GROUP_MAPPING_LIMIT, SSO_SESSION_HOURS, ExternalIdentity, IdentityProvider
from .people import SAVED_VIEW_LIMIT, SAVED_VIEW_NAME_MAX, SavedView, UserProfile
from .notifications import CHANNEL_LIMIT, NOTIFICATION_EVENTS, NOTIFICATION_RETENTION_DAYS, NOTIFICATION_SEVERITIES, NotificationChannel, NotificationDelivery, NotificationPreference, UserNotification

__all__ = [
    "Workspace",
    "WorkspaceMembership",
    "WorkspaceInvitation",
    "AuditEntry",
    "IngestionKey",
    "WorkspaceService",
    "ServiceMapEntry",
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
    "FaultTarget",
    "GroundTruthWindow",
    "DetectorEvaluation",
    "NotificationChannel",
    "NotificationDelivery",
    "UserNotification",
    "NotificationPreference",
    "IdentityProvider",
    "ExternalIdentity",
    "SavedView",
    "UserProfile",
]
