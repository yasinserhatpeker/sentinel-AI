import { workspaceHeaders } from "../api/workspace-context";
import { TelemetryApiError } from "../telemetry/types";
import type { ChannelInput, InboxItem, NotificationChannel, NotificationPreference } from "./types";

async function request<T>(path: string, token: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(path, {
    ...options,
    headers: { Authorization: `Bearer ${token}`, ...workspaceHeaders(), ...(options.body ? { "Content-Type": "application/json" } : {}) },
  });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { error?: { code?: string } } | null;
    throw new TelemetryApiError(body?.error?.code ?? "request_failed", response.status, "Notification request failed");
  }
  return (response.status === 204 ? undefined : response.json()) as Promise<T>;
}

const base = "/api/notifications/v1";

export const getChannels = (token: string) => request<{ results: NotificationChannel[] }>(`${base}/channels/`, token);
export const createChannel = (token: string, input: ChannelInput) =>
  request<NotificationChannel>(`${base}/channels/`, token, { method: "POST", body: JSON.stringify(input) });
export const updateChannel = (token: string, id: string, input: ChannelInput) =>
  request<NotificationChannel>(`${base}/channels/${id}/`, token, { method: "PATCH", body: JSON.stringify(input) });
export const deleteChannel = (token: string, id: string) => request<void>(`${base}/channels/${id}/`, token, { method: "DELETE" });
export const testChannel = (token: string, id: string) =>
  request<{ status: "sent" | "failed"; error_code: string }>(`${base}/channels/${id}/test/`, token, { method: "POST", body: "{}" });

export const getInbox = (token: string, options: { unread?: boolean; before?: string } = {}) => {
  const query = new URLSearchParams();
  if (options.unread) query.set("unread", "1");
  if (options.before) query.set("before", options.before);
  const suffix = query.toString() ? `?${query}` : "";
  return request<{ results: InboxItem[]; next_before: string | null }>(`${base}/inbox/${suffix}`, token);
};
export const getUnreadCount = (token: string) => request<{ count: number }>(`${base}/inbox/unread-count/`, token);
export const markRead = (token: string, target: { ids: string[] } | { all: true }) =>
  request<{ marked: number }>(`${base}/inbox/read/`, token, { method: "POST", body: JSON.stringify(target) });

export const getPreference = (token: string) => request<NotificationPreference>(`${base}/preferences/`, token);
export const savePreference = (token: string, value: NotificationPreference) =>
  request<NotificationPreference>(`${base}/preferences/`, token, { method: "PUT", body: JSON.stringify(value) });
