// Fault experiment and detector evaluation contracts (`fault-experiments.v1`, `evaluations.v1`).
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
