import { workspaceHeaders } from "../api/workspace-context";
import { TelemetryApiError } from "../telemetry/types";
import type { MemberRole } from "../workspace/types";

export type SsoRole = Exclude<MemberRole, "owner">;
export interface GroupRole { group: string; role: SsoRole }
export interface SsoSettings {
  enabled: boolean; require_sso: boolean;
  // Only the owner gets the fields below.
  issuer?: string; client_id?: string; has_secret?: boolean; default_role?: SsoRole; group_claim?: string;
  group_roles?: GroupRole[]; only_mapped_groups?: boolean; redirect_uri?: string;
}
export interface SsoInput {
  issuer: string; client_id: string; client_secret?: string; default_role: SsoRole; group_claim: string;
  group_roles: GroupRole[]; only_mapped_groups: boolean; require_sso: boolean;
}

async function request<T>(path: string, token: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(path, {
    ...options,
    headers: { Authorization: `Bearer ${token}`, ...workspaceHeaders(), ...(options.body ? { "Content-Type": "application/json" } : {}) },
  });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { error?: { code?: string } } | null;
    throw new TelemetryApiError(body?.error?.code ?? "request_failed", response.status, "SSO request failed");
  }
  return (response.status === 204 ? undefined : response.json()) as Promise<T>;
}

export const getSso = (token: string) => request<SsoSettings>("/api/workspaces/v1/sso/", token);
export const saveSso = (token: string, input: SsoInput) =>
  request<SsoSettings>("/api/workspaces/v1/sso/", token, { method: "PUT", body: JSON.stringify(input) });
export const removeSso = (token: string) => request<void>("/api/workspaces/v1/sso/", token, { method: "DELETE" });
export const startLink = (token: string, workspace: string) =>
  request<{ redirect: string }>("/api/auth/v1/sso/link/", token, { method: "POST", body: JSON.stringify({ workspace }) });

/** The browser leaves the app for the provider; the slug is lower-case letters, digits and hyphens. */
export function startUrl(slug: string): string | null {
  const clean = slug.trim().toLowerCase();
  return /^[a-z0-9][a-z0-9-]{0,47}$/.test(clean) ? `/api/auth/v1/sso/${clean}/start/` : null;
}
