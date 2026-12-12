import { defineCopy } from "../i18n";
import type { IncidentDeployment, IncidentDetail } from "./types";

export interface TimelineEntry {
  key: string;
  at: string;
  /** One plain sentence, without the time. */
  title: string;
  detail: string;
  release: boolean;
}

type TimelineEvent = IncidentDetail["timeline"][number];

const copy = defineCopy({
  tr: {
    opened: "Olay açıldı",
    linked: (service: string) => `${service} normalin dışına çıktı`,
    linkedUnknown: "Bir ölçüm normalin dışına çıktı",
    status: { open: "Olay yeniden açıldı", investigating: "Olay incelemeye alındı", resolved: "Olay kapatıldı" } as Record<string, string>,
    statusOther: "Olayın durumu değişti",
    owner: "Olayın sahibi değişti",
    autoResolved: "Servis normale döndü, olay kendiliğinden kapandı",
    rootTo: (service: string) => `Olayın başladığı servis ${service} olarak güncellendi`,
    root: "Olayın başladığı servis güncellendi",
    release: (service: string, id: string) => `${service} servisine ${id} sürümü yayınlandı`,
    dependencyRelease: (service: string, id: string) => `Bağımlı servis ${service} için ${id} sürümü yayınlandı`,
    before: (minutes: number) => `olaydan ${minutes} dakika önce`,
    after: (minutes: number) => `olay başladıktan ${minutes} dakika sonra`,
    same: "olayla aynı dakikada",
    sentence: (release: string, when: string) => `${release}, ${when}.`,
  },
  en: {
    opened: "Incident opened",
    linked: (service: string) => `${service} went outside its normal`,
    linkedUnknown: "A measurement went outside its normal",
    status: { open: "Incident reopened", investigating: "Incident taken under investigation", resolved: "Incident resolved" },
    statusOther: "Incident status changed",
    owner: "Incident owner changed",
    autoResolved: "Service back to normal, incident closed by itself",
    rootTo: (service: string) => `Starting service updated to ${service}`,
    root: "Starting service updated",
    release: (service: string, id: string) => `Release ${id} of ${service} went out`,
    dependencyRelease: (service: string, id: string) => `Release ${id} of the dependency ${service} went out`,
    before: (minutes: number) => (minutes === 1 ? "1 minute before the incident" : `${minutes} minutes before the incident`),
    after: (minutes: number) => (minutes === 1 ? "1 minute after the incident started" : `${minutes} minutes after the incident started`),
    same: "in the same minute as the incident",
    sentence: (release: string, when: string) => `${release} ${when}.`,
  },
});

function releaseWhen(minutes: number): string {
  if (minutes > 0) return copy().before(minutes);
  if (minutes < 0) return copy().after(-minutes);
  return copy().same;
}

function releaseTitle(item: IncidentDeployment): string {
  return item.relation === "dependency" ? copy().dependencyRelease(item.service, item.deployment_id) : copy().release(item.service, item.deployment_id);
}

/** One sentence per release near the incident, for the deviation section. */
export function releaseSentence(item: IncidentDeployment): string {
  return copy().sentence(releaseTitle(item), releaseWhen(item.minutes_before_start));
}

/** Releases near the incident, oldest first. */
export function incidentReleases(incident: IncidentDetail): IncidentDeployment[] {
  return [...(incident.context.deployments ?? [])].sort((left, right) => Date.parse(left.deployed_at) - Date.parse(right.deployed_at));
}

function eventTitle(event: TimelineEvent, incident: IncidentDetail): string {
  const text = copy();
  switch (event.event_type) {
    case "opened":
      return text.opened;
    case "anomaly_linked": {
      const service = incident.anomalies?.find((item) => item.decision_id === event.decision_id)?.service;
      return service ? text.linked(service) : text.linkedUnknown;
    }
    case "status_changed":
      return text.status[event.details?.to ?? ""] ?? text.statusOther;
    case "owner_changed":
      return text.owner;
    case "auto_resolved":
      return text.autoResolved;
    case "root_changed":
      return event.details?.to ? text.rootTo(event.details.to) : text.root;
    default:
      return text.statusOther;
  }
}

/** Incident events and nearby releases in one list of plain sentences, oldest first. */
export function timelineEntries(incident: IncidentDetail): TimelineEntry[] {
  const events: TimelineEntry[] = incident.timeline.map((event, index) => ({
    key: `event-${index}`,
    at: event.occurred_at,
    title: eventTitle(event, incident),
    detail: "",
    release: false,
  }));
  const releases: TimelineEntry[] = incidentReleases(incident).map((item) => ({
    key: item.evidence_id,
    at: item.deployed_at,
    title: releaseTitle(item),
    detail: releaseWhen(item.minutes_before_start),
    release: true,
  }));
  return [...events, ...releases].sort((left, right) => Date.parse(left.at) - Date.parse(right.at));
}
