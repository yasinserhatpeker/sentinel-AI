export type NotificationEvent = "incident.opened" | "incident.severity_raised" | "incident.resolved";
export type NotificationSeverity = "warning" | "critical";
export type ChannelKind = "slack" | "teams";

export const NOTIFICATION_EVENTS: NotificationEvent[] = ["incident.opened", "incident.severity_raised", "incident.resolved"];

export interface NotificationChannel {
  id: string;
  kind: ChannelKind;
  name: string;
  url_hint: string;
  events: NotificationEvent[];
  min_severity: NotificationSeverity;
  language: "tr" | "en";
  enabled: boolean;
  last_delivery: { status: "pending" | "sent" | "failed"; event: string; at: string; error_code: string } | null;
  created_at: string;
  updated_at: string;
}

export interface ChannelInput {
  kind?: ChannelKind;
  name?: string;
  url?: string;
  events?: NotificationEvent[];
  min_severity?: NotificationSeverity;
  language?: "tr" | "en";
  enabled?: boolean;
}

export interface InboxItem {
  id: string;
  incident_id: string;
  event: NotificationEvent;
  severity: string;
  root_service: string | null;
  incident_status: string | null;
  created_at: string;
  read_at: string | null;
}

export interface NotificationPreference {
  in_app_enabled: boolean;
  events: NotificationEvent[];
  min_severity: NotificationSeverity;
}
