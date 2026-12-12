import { locale, type Locale } from "../i18n";
import { request, scoped } from "../api/request";
import { activeEnvironment } from "../api/workspace-context";
import type { AnalysisScope, AnomalyDetailResponse, AnomalyListResponse, IncidentDetailResponse, IncidentDifferenceResponse, IncidentListResponse, IncidentSimilarResponse, TraceDetailResponse } from "./types";

export const getAnomalies = (token: string, scope: AnalysisScope) => request<AnomalyListResponse>(scoped("/api/anomalies/v1/", scope), token);
export const getAnomaly = (token: string, id: string) => request<AnomalyDetailResponse>(`/api/anomalies/v1/${id}/?environment=${encodeURIComponent(activeEnvironment())}`, token);
export const getIncidents = (token: string, scope: AnalysisScope) => request<IncidentListResponse>(scoped("/api/incidents/v1/", { ...scope, limit: "100" }), token);
export const getIncident = (token: string, id: string, service: string) => request<IncidentDetailResponse>(`/api/incidents/v1/${id}/?${new URLSearchParams({ environment: activeEnvironment(), service, language: locale.value })}`, token);
const incidentScope = (service: string) => new URLSearchParams({ environment: activeEnvironment(), service, language: locale.value });
export const getIncidentDifference = (token: string, id: string, service: string) => request<IncidentDifferenceResponse>(`/api/incidents/v1/${id}/difference/?${incidentScope(service)}`, token);
export const getSimilarIncidents = (token: string, id: string, service: string) => request<IncidentSimilarResponse>(`/api/incidents/v1/${id}/similar/?${incidentScope(service)}`, token);
export const getTrace = (token: string, traceId: string, observedAt: string) => {
  const observed = new Date(observedAt).getTime();
  const query = new URLSearchParams({ environment: activeEnvironment(), service: "*", start: new Date(observed - 60 * 60 * 1000).toISOString(), end: new Date(observed + 60 * 60 * 1000).toISOString() });
  return request<TraceDetailResponse>(`/api/traces/v1/${encodeURIComponent(traceId)}/?${query}`, token);
};
export const setIncidentStatus = (token: string, id: string, service: string, status: "investigating" | "resolved") => request<IncidentDetailResponse>(`/api/incidents/v1/${id}/status/`, token, { method: "POST", body: JSON.stringify({ environment: activeEnvironment(), service, status, language: locale.value }) });
export const analyzeIncident = (token: string, id: string, service: string) => request<{ schema_version: "incident-analysis.v1"; analysis_id: string; status: "pending"; language: Locale }>(`/api/incidents/v1/${id}/analyze/`, token, { method: "POST", body: JSON.stringify({ environment: activeEnvironment(), service, language: locale.value }) });
