import type { AnalysisScope } from "../incidents/types";
import { TelemetryApiError } from "../telemetry/types";
import { workspaceHeaders } from "./workspace-context";

// Authenticated JSON requests shared by the incident and experiment API clients.
function authHeaders(token: string, json = false): HeadersInit {
  return { Authorization: `Bearer ${token}`, ...workspaceHeaders(), ...(json ? { "Content-Type": "application/json" } : {}) };
}

export async function request<T>(path: string, token: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(path, { ...options, headers: { ...authHeaders(token, Boolean(options.body)), ...(options.headers ?? {}) } });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { error?: { code?: string } } | null;
    throw new TelemetryApiError(body?.error?.code ?? "request_failed", response.status, "Analysis request failed");
  }
  return response.json() as Promise<T>;
}

export function scoped(path: string, scope: AnalysisScope): string {
  return `${path}?${new URLSearchParams({ ...scope, limit: scope.limit ?? "200" })}`;
}
