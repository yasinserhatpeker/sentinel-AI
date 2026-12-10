"""API views of the sentinel app, grouped by domain. `urls.py` imports from here."""

from .health import (
    HealthView,
)
from .orders import (
    OrderCreateView,
)
from .ingestion import (
    TelemetryIngestView,
    OtlpTracesView,
    OtlpMetricsView,
    TechnicalEvidenceIngestView,
    DeploymentIngestView,
)
from .telemetry import (
    TraceDetailView,
    TelemetryServiceListView,
    TelemetryQualityView,
    TelemetrySeriesView,
    TelemetryAggregateListView,
)
from .overview import (
    SystemOverviewView,
)
from .incidents import (
    IncidentListView,
    IncidentScopedView,
    IncidentDetailView,
    IncidentStatusView,
    IncidentAnalyzeView,
)
from .detection import (
    AnomalyListView,
    AnomalyDetailView,
    ModelListView,
    ModelReadinessView,
    ModelTrainView,
    ModelActivateView,
    ModelPromotionReviewView,
    LstmPrototypeTrainView,
    EvaluationListView,
)
from .faults import (
    FaultExperimentListCreateView,
    FaultExperimentActionView,
    FaultExperimentStopView,
    FaultExperimentRepeatView,
)

__all__ = [
    "HealthView",
    "OrderCreateView",
    "TelemetryIngestView",
    "OtlpTracesView",
    "OtlpMetricsView",
    "TechnicalEvidenceIngestView",
    "DeploymentIngestView",
    "TraceDetailView",
    "TelemetryServiceListView",
    "TelemetryQualityView",
    "TelemetrySeriesView",
    "TelemetryAggregateListView",
    "SystemOverviewView",
    "IncidentListView",
    "IncidentScopedView",
    "IncidentDetailView",
    "IncidentStatusView",
    "IncidentAnalyzeView",
    "AnomalyListView",
    "AnomalyDetailView",
    "ModelListView",
    "ModelReadinessView",
    "ModelTrainView",
    "ModelActivateView",
    "ModelPromotionReviewView",
    "LstmPrototypeTrainView",
    "EvaluationListView",
    "FaultExperimentListCreateView",
    "FaultExperimentActionView",
    "FaultExperimentStopView",
    "FaultExperimentRepeatView",
]
