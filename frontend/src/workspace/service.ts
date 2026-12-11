import { TelemetryApiError } from "../telemetry/types";
import { workspaceHeaders } from "../api/workspace-context";
import type { AccountSummary, AuditPage, ServiceMapEntry, CurrentWorkspace, IngestionKey, Invitation, Member, MemberRole, ProjectResetResult, WorkspaceSummary } from "./types";

async function request<T>(path: string, token: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(path, {
    ...options,
    headers: { Authorization: `Bearer ${token}`, ...workspaceHeaders(), ...(options.body ? { "Content-Type": "application/json" } : {}), ...(options.headers as Record<string, string> | undefined) },
  });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { error?: { code?: string } } | null;
    throw new TelemetryApiError(body?.error?.code ?? "request_failed", response.status, "Workspace request failed");
  }
  return response.json() as Promise<T>;
}

export const getCurrentWorkspace = (token: string) => request<CurrentWorkspace>("/api/workspaces/v1/current/", token);
export const getWorkspaces = (token: string) => request<{ results: WorkspaceSummary[]; account?: AccountSummary }>("/api/workspaces/v1/", token);
export const createProject = (token: string, name: string) =>
  request<CurrentWorkspace>("/api/workspaces/v1/", token, { method: "POST", body: JSON.stringify({ name }) });
/** Renames the selected project, or the project named by `slug` without switching to it. */
export const renameProject = (token: string, name: string, slug?: string) =>
  request<CurrentWorkspace>("/api/workspaces/v1/current/", token, {
    method: "PATCH", body: JSON.stringify({ name }), ...(slug ? { headers: { "X-Sentinel-Workspace": slug } } : {}),
  });
export const resetProject = (token: string) =>
  request<ProjectResetResult>("/api/workspaces/v1/current/reset/", token, { method: "POST", body: "{}" });
/** The project's declared services: what each does and which services it calls. */
export const getServiceMap = (token: string) => request<{ services: ServiceMapEntry[] }>("/api/workspaces/v1/service-map/", token);
export const getIngestionKeys = (token: string) => request<{ results: IngestionKey[] }>("/api/workspaces/v1/keys/", token);
export const createIngestionKey = (token: string, label: string) =>
  request<{ key: IngestionKey; token: string }>("/api/workspaces/v1/keys/", token, { method: "POST", body: JSON.stringify({ label }) });
export const revokeIngestionKey = (token: string, id: string) =>
  request<{ key: IngestionKey }>(`/api/workspaces/v1/keys/${id}/revoke/`, token, { method: "POST", body: "{}" });

export const getMembers = (token: string) => request<{ results: Member[]; invitations: Invitation[] }>("/api/workspaces/v1/members/", token);
/** Returns the one-time token; it is never shown again. */
export const inviteMember = (token: string, role: MemberRole) =>
  request<{ invitation: Invitation; token: string }>("/api/workspaces/v1/members/", token, { method: "POST", body: JSON.stringify({ role }) });
export const changeMemberRole = (token: string, id: number, role: MemberRole) =>
  request<{ member: Member }>(`/api/workspaces/v1/members/${id}/`, token, { method: "PATCH", body: JSON.stringify({ role }) });
export async function removeMember(token: string, id: number): Promise<void> {
  const response = await fetch(`/api/workspaces/v1/members/${id}/`, { method: "DELETE", headers: { Authorization: `Bearer ${token}`, ...workspaceHeaders() } });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { error?: { code?: string } } | null;
    throw new TelemetryApiError(body?.error?.code ?? "request_failed", response.status, "Workspace request failed");
  }
}
export const revokeInvitation = (token: string, id: string) =>
  request<{ invitation: Invitation }>(`/api/workspaces/v1/invitations/${id}/revoke/`, token, { method: "POST", body: "{}" });
export const acceptInvitation = (token: string, invitation: string) =>
  request<{ workspace: { slug: string; name: string }; role: MemberRole }>("/api/workspaces/v1/invitations/accept/", token, {
    method: "POST", body: JSON.stringify({ token: invitation }),
  });
export const setAuditRetention = (token: string, days: number) =>
  request<CurrentWorkspace>("/api/workspaces/v1/current/", token, { method: "PATCH", body: JSON.stringify({ audit_retention_days: days }) });

export interface AuditQuery { page?: number; action?: string }
export function getAuditPage(token: string, query: AuditQuery = {}) {
  const params = new URLSearchParams({ page: String(query.page ?? 1), page_size: "50" });
  if (query.action) params.set("action", query.action);
  return request<AuditPage>(`/api/audit/v1/?${params}`, token);
}
/** The export streams a file; the caller saves the blob. */
export async function exportAudit(token: string, start: string, end: string, fileFormat: "csv" | "jsonl"): Promise<Blob> {
  const params = new URLSearchParams({ start, end, file_format: fileFormat });
  const response = await fetch(`/api/audit/v1/export/?${params}`, { headers: { Authorization: `Bearer ${token}`, ...workspaceHeaders() } });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { error?: { code?: string } } | null;
    throw new TelemetryApiError(body?.error?.code ?? "request_failed", response.status, "Workspace request failed");
  }
  return response.blob();
}
