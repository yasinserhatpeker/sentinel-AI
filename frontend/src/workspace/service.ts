import { TelemetryApiError } from "../telemetry/types";
import { workspaceHeaders } from "../api/workspace-context";
import type { AccountSummary, CurrentWorkspace, IngestionKey, ProjectResetResult, WorkspaceSummary } from "./types";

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
export const getIngestionKeys = (token: string) => request<{ results: IngestionKey[] }>("/api/workspaces/v1/keys/", token);
export const createIngestionKey = (token: string, label: string) =>
  request<{ key: IngestionKey; token: string }>("/api/workspaces/v1/keys/", token, { method: "POST", body: JSON.stringify({ label }) });
export const revokeIngestionKey = (token: string, id: string) =>
  request<{ key: IngestionKey }>(`/api/workspaces/v1/keys/${id}/revoke/`, token, { method: "POST", body: "{}" });
