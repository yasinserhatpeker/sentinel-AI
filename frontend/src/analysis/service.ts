import { locale, type Locale } from "../i18n";
import { TelemetryApiError } from "../telemetry/types";
import { activeEnvironment, workspaceHeaders } from "../api/workspace-context";
import type { AnalysisScope, AnomalyDetailResponse, EvaluationListResponse, AnomalyListResponse, FaultListResponse, FaultResponse, IncidentDetailResponse, IncidentListResponse, TraceDetailResponse } from "./types";

function authHeaders(token: string, json = false): HeadersInit {
  return { Authorization: `Bearer ${token}`, ...workspaceHeaders(), ...(json ? { "Content-Type": "application/json" } : {}) };
}

async function request<T>(path: string, token: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(path, { ...options, headers: { ...authHeaders(token, Boolean(options.body)), ...(options.headers ?? {}) } });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { error?: { code?: string } } | null;
    throw new TelemetryApiError(body?.error?.code ?? "request_failed", response.status, "Analysis request failed");
  }
  return response.json() as Promise<T>;
}

function scoped(path: string, scope: AnalysisScope): string {
  return `${path}?${new URLSearchParams({ ...scope, limit: scope.limit ?? "200" })}`;
}

export const getAnomalies = (token: string, scope: AnalysisScope) => request<AnomalyListResponse>(scoped("/api/anomalies/v1/", scope), token);
export const getAnomaly = (token: string, id: string) => request<AnomalyDetailResponse>(`/api/anomalies/v1/${id}/?environment=${encodeURIComponent(activeEnvironment())}`, token);
export const getIncidents = (token: string, scope: AnalysisScope) => request<IncidentListResponse>(scoped("/api/incidents/v1/", { ...scope, limit: "100" }), token);
export const getIncident = (token: string, id: string, service: string) => request<IncidentDetailResponse>(`/api/incidents/v1/${id}/?${new URLSearchParams({ environment: activeEnvironment(), service, language: locale.value })}`, token);
export const getTrace = (token: string, traceId: string, observedAt: string) => {
  const observed = new Date(observedAt).getTime();
  const query = new URLSearchParams({ environment: activeEnvironment(), service: "*", start: new Date(observed - 60 * 60 * 1000).toISOString(), end: new Date(observed + 60 * 60 * 1000).toISOString() });
  return request<TraceDetailResponse>(`/api/traces/v1/${encodeURIComponent(traceId)}/?${query}`, token);
};
export const setIncidentStatus = (token: string, id: string, service: string, status: "investigating" | "resolved") => request<IncidentDetailResponse>(`/api/incidents/v1/${id}/status/`, token, { method: "POST", body: JSON.stringify({ environment: activeEnvironment(), service, status, language: locale.value }) });
export const analyzeIncident = (token: string, id: string, service: string) => request<{ schema_version: "incident-analysis.v1"; analysis_id: string; status: "pending"; language: Locale }>(`/api/incidents/v1/${id}/analyze/`, token, { method: "POST", body: JSON.stringify({ environment: activeEnvironment(), service, language: locale.value }) });
export const getFaultExperiments = (token: string, scope: AnalysisScope) => request<FaultListResponse>(scoped("/api/fault-experiments/v1/", scope), token);
export const createFaultExperiment = (token: string, body: object) => request<FaultResponse>("/api/fault-experiments/v1/", token, { method: "POST", body: JSON.stringify(body) });
export const stopFaultExperiment = (token: string, id: string) => request<FaultResponse>(`/api/fault-experiments/v1/${id}/stop/`, token, { method: "POST", body: JSON.stringify({ environment: activeEnvironment() }) });
export const repeatFaultExperiment = (token: string, id: string) => request<FaultResponse>(`/api/fault-experiments/v1/${id}/repeat/`, token, { method: "POST", body: JSON.stringify({ environment: activeEnvironment() }) });
export const getEvaluations = (token: string, scope: AnalysisScope) => request<EvaluationListResponse>(scoped("/api/evaluations/v1/", scope), token);
