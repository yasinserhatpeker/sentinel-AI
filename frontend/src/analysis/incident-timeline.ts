import type { IncidentDetail } from "./types";

export interface TimelineEntry {
  key: string;
  at: string;
  title: string;
  detail: string;
  release: boolean;
}

const EVENT_NAME: Record<string, string> = {
  opened: "Olay açıldı",
  anomaly_linked: "Ölçüm olaya bağlandı",
  status_changed: "Durum değişti",
  auto_resolved: "Servis normale döndü, olay kapandı",
};

// Rule-driven steps are recorded with the system actor. The operator sees them as Sentinel.
export const actorName = (actor: string) => (actor === "system" ? "Sentinel" : actor);

function releaseDetail(minutes: number): string {
  if (minutes > 0) return `olaydan ${minutes} dakika önce`;
  if (minutes < 0) return `olay başladıktan ${-minutes} dakika sonra`;
  return "olayla aynı dakikada";
}

/** Incident events and nearby releases in one list, oldest first. */
export function timelineEntries(incident: IncidentDetail): TimelineEntry[] {
  const events: TimelineEntry[] = incident.timeline.map((event, index) => ({
    key: `event-${index}`,
    at: event.occurred_at,
    title: EVENT_NAME[event.event_type] ?? event.event_type,
    detail: event.actor ? actorName(event.actor) : "",
    release: false,
  }));
  const releases: TimelineEntry[] = (incident.context.deployments ?? []).map((item) => ({
    key: item.evidence_id,
    at: item.deployed_at,
    title: `Yeni sürüm yayınlandı · ${item.service} · ${item.deployment_id}`,
    detail: [item.relation === "dependency" ? "bağımlı servis" : "", releaseDetail(item.minutes_before_start)].filter(Boolean).join(" · "),
    release: true,
  }));
  return [...events, ...releases].sort((left, right) => Date.parse(left.at) - Date.parse(right.at));
}
