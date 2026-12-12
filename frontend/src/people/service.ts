import { request } from "../api/request";
import { activeEnvironment, workspaceHeaders } from "../api/workspace-context";
import type { Locale } from "../i18n";
import type { IncidentDetailResponse } from "../incidents/types";

/* Saved views, incident owner and profile (spec dashboard-saved-views-and-ownership). */

export interface SavedViewFilter { v: 1; service: string; severity: "all" | "warning" | "critical"; tab: "all" | "open" | "investigating" | "resolved"; owner: "any" | "me" | "none" }
export interface SavedView { id: string; name: string; filter: SavedViewFilter; created_at: string; updated_at: string }
export interface OwnerCandidate { id: number; name: string; is_self: boolean }
export interface Profile { schema_version: "profile.v1"; id: number; name: string; username: string; email: string; language: Locale; theme: "light" | "dark" }

const json = (method: string, body: unknown): RequestInit => ({ method, body: JSON.stringify(body) });

export const getViews = (token: string) => request<{ results: SavedView[] }>("/api/views/v1/", token);
export const createView = (token: string, name: string, filter: SavedViewFilter) => request<{ view: SavedView }>("/api/views/v1/", token, json("POST", { name, filter }));
export const updateView = (token: string, id: string, name: string, filter: SavedViewFilter) => request<{ view: SavedView }>(`/api/views/v1/${id}/`, token, json("PUT", { name, filter }));
export async function deleteView(token: string, id: string) {
  // 204 has no body, so this does not go through request().
  const response = await fetch(`/api/views/v1/${id}/`, { method: "DELETE", headers: { Authorization: `Bearer ${token}`, ...workspaceHeaders() } });
  if (!response.ok && response.status !== 404) throw new Error("saved_view_delete_failed");
}

export const getOwnerCandidates = (token: string) => request<{ results: OwnerCandidate[] }>("/api/incidents/v1/owners/", token);
export const setIncidentOwner = (token: string, id: string, owner: "me" | number | null, language: Locale) =>
  request<IncidentDetailResponse>(`/api/incidents/v1/${id}/owner/`, token, json("PUT", { environment: activeEnvironment(), service: "*", language, owner }));

export const getProfile = (token: string) => request<Profile>("/api/me/v1/profile/", token);
export const saveProfile = (token: string, change: Partial<Pick<Profile, "name" | "language" | "theme">>) => request<Profile>("/api/me/v1/profile/", token, json("PATCH", change));
