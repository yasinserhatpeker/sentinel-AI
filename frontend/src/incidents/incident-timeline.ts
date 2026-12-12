import { defineCopy } from "../i18n";
import type { IncidentDetail } from "./types";

export interface TimelineEntry {
  key: string;
  at: string;
  title: string;
  detail: string;
  release: boolean;
}

const copy = defineCopy({
  tr: {
    events: {
      opened: "Olay açıldı",
      anomaly_linked: "Ölçüm olaya bağlandı",
      status_changed: "Durum değişti",
      owner_changed: "Sahibi değişti",
      auto_resolved: "Servis normale döndü, olay kapandı",
      root_changed: "Kaynak servis güncellendi",
    } as Record<string, string>,
    before: (minutes: number) => `olaydan ${minutes} dakika önce`,
    after: (minutes: number) => `olay başladıktan ${minutes} dakika sonra`,
    same: "olayla aynı dakikada",
    release: (service: string, id: string) => `Yeni sürüm yayınlandı · ${service} · ${id}`,
    dependency: "bağımlı servis",
  },
  en: {
    events: {
      opened: "Incident opened",
      anomaly_linked: "Measurement linked to the incident",
      status_changed: "Status changed",
      owner_changed: "Owner changed",
      auto_resolved: "Service back to normal, incident closed",
      root_changed: "Source service updated",
    },
    before: (minutes: number) => (minutes === 1 ? "1 minute before the incident" : `${minutes} minutes before the incident`),
    after: (minutes: number) => (minutes === 1 ? "1 minute after the incident started" : `${minutes} minutes after the incident started`),
    same: "in the same minute as the incident",
    release: (service: string, id: string) => `New release · ${service} · ${id}`,
    dependency: "dependency",
  },
});

// Rule-driven steps are recorded with the system actor. The operator sees them as Sentinel.
export const actorName = (actor: string) => (actor === "system" ? "Sentinel" : actor);

function releaseDetail(minutes: number): string {
  if (minutes > 0) return copy().before(minutes);
  if (minutes < 0) return copy().after(-minutes);
  return copy().same;
}

/** Incident events and nearby releases in one list, oldest first. */
export function timelineEntries(incident: IncidentDetail): TimelineEntry[] {
  const events: TimelineEntry[] = incident.timeline.map((event, index) => ({
    key: `event-${index}`,
    at: event.occurred_at,
    title: copy().events[event.event_type] ?? event.event_type,
    detail: event.actor ? actorName(event.actor) : "",
    release: false,
  }));
  const releases: TimelineEntry[] = (incident.context.deployments ?? []).map((item) => ({
    key: item.evidence_id,
    at: item.deployed_at,
    title: copy().release(item.service, item.deployment_id),
    detail: [item.relation === "dependency" ? copy().dependency : "", releaseDetail(item.minutes_before_start)].filter(Boolean).join(" · "),
    release: true,
  }));
  return [...events, ...releases].sort((left, right) => Date.parse(left.at) - Date.parse(right.at));
}
