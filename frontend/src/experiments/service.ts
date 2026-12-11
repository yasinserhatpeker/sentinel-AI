import { request, scoped } from "../api/request";
import { activeEnvironment } from "../api/workspace-context";
import type { AnalysisScope } from "../incidents/types";
import type { EvaluationListResponse, FaultListResponse, FaultResponse } from "./types";

export const getFaultExperiments = (token: string, scope: AnalysisScope) => request<FaultListResponse>(scoped("/api/fault-experiments/v1/", scope), token);
export const createFaultExperiment = (token: string, body: object) => request<FaultResponse>("/api/fault-experiments/v1/", token, { method: "POST", body: JSON.stringify(body) });
export const stopFaultExperiment = (token: string, id: string) => request<FaultResponse>(`/api/fault-experiments/v1/${id}/stop/`, token, { method: "POST", body: JSON.stringify({ environment: activeEnvironment() }) });
export const repeatFaultExperiment = (token: string, id: string) => request<FaultResponse>(`/api/fault-experiments/v1/${id}/repeat/`, token, { method: "POST", body: JSON.stringify({ environment: activeEnvironment() }) });
/** Services the demo system declares for experiments, with the faults each accepts. */
export const getFaultTargets = (token: string) => request<{ schema_version: "fault-targets.v1"; targets: Array<{ service: string; fault_types: string[] }> }>("/api/fault-experiments/v1/targets/", token);
export const getEvaluations = (token: string, scope: AnalysisScope) => request<EvaluationListResponse>(scoped("/api/evaluations/v1/", scope), token);
