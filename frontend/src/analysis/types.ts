export type Severity = "normal" | "warning" | "critical";
export type AnalysisScope = { environment: string; service: string; start: string; end: string; limit?: string; all_time?: string };

export interface Anomaly {
  id: string; environment: string; service: string; window_start: string;
  detector_type: string; detector_version: string; configuration_version: string;
  model_version: string | null; score: number | null; threshold: number | null;
  raw_score: number | null; raw_threshold: number | null;
  is_anomaly: boolean; severity: Severity; reasons: string[];
  evidence?: Record<string, number | string | null>;
}
export interface AnomalyListResponse { schema_version: "anomalies.v1"; scope: AnalysisScope; results: Anomaly[] }
export interface AnomalyDetailResponse { schema_version: "anomalies.v1"; anomaly: Anomaly }

export interface IncidentSummary {
  id: string; environment: string; root_service: string; services: string[];
  status: "open" | "investigating" | "resolved"; severity: Severity;
  started_at: string; last_seen_at: string; resolved_at: string | null;
  correlation_version: string; anomaly_count: number;
  /** List items only: status of the latest analysis, null when none was requested. */
  analysis_status?: "pending" | "complete" | "failed" | null;
}
export interface IncidentEvidence {
  evidence_id: string; kind: "log" | "span"; service: string; observed_at: string;
  event_code: string; severity: string; duration_ms: number | null;
  deployment_id: string | null; trace_id: string | null; correlation_id: string | null;
}
export interface IncidentContext {
  schema_version: "root-cause-context.v1" | "root-cause-context.v2"; evidence_ids: string[];
  availability: { metrics: boolean; logs: boolean; traces: boolean; deployments: boolean };
  decisions: Array<{ evidence_id: string; service: string; window_start: string; severity: Severity; detector_type: string; model_version: string | null; correlation_rule: string; metrics: Record<string, number> }>;
  technical_evidence: IncidentEvidence[];
  deployment_references: Array<{ evidence_id: string; service: string; observed_at: string; deployment_id: string; trace_id: string | null }>;
  /** Context v2: releases of member services and their direct dependencies near the start. */
  deployments?: IncidentDeployment[];
}
export interface IncidentDeployment {
  evidence_id: string; service: string; relation: "member" | "dependency"; deployment_id: string;
  deployed_at: string; minutes_before_start: number; commit: string | null; description: string | null;
}
export interface IncidentDetail extends IncidentSummary {
  anomalies: Array<{ decision_id: string; service: string; window_start: string; severity: Severity; detector_type: string; correlation_reason: string }>;
  timeline: Array<{ event_type: string; occurred_at: string; actor: string; decision_id: string | null; details: Record<string, string> }>;
  context: IncidentContext;
  /** Languages that already have a finished suggestion; `analysis` is only ever the reader's language. */
  analysis_languages?: Array<"tr" | "en">;
  analysis: null | { id: string; status: "pending" | "complete" | "failed"; language?: "tr" | "en"; provider_model: string | null; result: null | { probable_root_cause: string; confidence: number; evidence_ids: string[]; alternative_hypotheses: string[]; next_steps: string[]; root_service?: string }; /** While pending: last attempt met a busy provider and a retry is queued. */ failure_code: string | null; created_at: string; completed_at: string | null; /** The incident grew after this suggestion was written. */ outdated?: boolean };
}
export interface IncidentListResponse { schema_version: "incidents.v1"; results: IncidentSummary[] }
export interface IncidentDetailResponse { schema_version: "incidents.v1"; incident: IncidentDetail }
export interface TraceDetailResponse {
  schema_version: "traces.v1"; environment: string; trace_id: string; truncated: boolean;
  events: Array<{ evidence_id: string; service: string; observed_at: string; kind: "log" | "span"; event_code: string; severity: string | null; duration_ms: number | null; deployment_id: string | null }>;
}

export interface FaultExperiment {
  id: string; environment: string; service: string; fault_type: string; status: string;
  parameters: Record<string, number>; duration_seconds: number; seed: number;
  repeated_from: string | null; created_at: string; started_at: string | null;
  expires_at: string | null; stopped_at: string | null; recovery_until: string | null;
  failure_reason: string | null;
}
export interface FaultListResponse { schema_version: "fault-experiments.v1"; results: FaultExperiment[] }
export interface FaultResponse { schema_version: "fault-experiments.v1"; experiment: FaultExperiment }

export interface DetectorEvaluation {
  id: string; experiment_id: string; detector_type: string; detector_version: string;
  configuration_version: string; model_version: string | null;
  detection_delay_seconds: number | null; evaluated_at: string;
}
export interface EvaluationListResponse { schema_version: "evaluations.v1"; results: DetectorEvaluation[] }
