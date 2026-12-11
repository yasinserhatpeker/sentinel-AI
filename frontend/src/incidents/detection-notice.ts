import { defineCopy } from "../i18n";
import type { Anomaly, IncidentSummary } from "./types";
import type { OverviewFault } from "../telemetry/types";

export interface DetectionNotice { experimentId: string; kind: "deviation" | "incident"; text: string; to: string; linkLabel: string }

const WINDOW_MS = 60_000;

/** Turkish locative for a service name as it is read aloud ("orders-api'de", "reporting-worker'da"). */
export function serviceAt(name: string, relative = false): string {
  const back = /(worker|job|cron|queue|db)$/i.test(name);
  return `${name}'${back ? "da" : "de"}${relative ? "ki" : ""}`;
}

const copy = defineCopy({
  tr: {
    withinMinute: "bir dakika içinde",
    minutes: (count: number) => `${count} dakikada`,
    caught: (service: string, delay: string) => `Sentinel ${serviceAt(service, true)} sapmayı ${delay} yakaladı`,
    seen: (service: string) => `Sentinel ${serviceAt(service)} sapma gördü`,
    toIncident: "Olaya git",
    toExperiment: "Deneye bak",
  },
  en: {
    withinMinute: "within a minute",
    minutes: (count: number) => (count === 1 ? "in 1 minute" : `in ${count} minutes`),
    caught: (service: string, delay: string) => `Sentinel caught the deviation on ${service} ${delay}`,
    seen: (service: string) => `Sentinel saw a deviation on ${service}`,
    toIncident: "Go to incident",
    toExperiment: "View experiment",
  },
});

function delayText(ms: number): string {
  if (ms < WINDOW_MS) return copy().withinMinute;
  return copy().minutes(Math.round(ms / WINDOW_MS));
}

/**
 * The live notice for one running experiment, from the service's flagged minutes and the
 * incidents that started after it. The time to detection is measured to the end of the
 * first flagged minute, when Sentinel could first have seen it.
 */
export function detectionNotice(fault: OverviewFault, anomalies: Anomaly[], incidents: IncidentSummary[]): DetectionNotice | null {
  if (!fault.started_at) return null;
  const started = Date.parse(fault.started_at);
  const after = (value: string) => Date.parse(value) >= started - WINDOW_MS;
  const first = anomalies.filter((item) => item.is_anomaly && item.service === fault.service && after(item.window_start))
    .sort((a, b) => Date.parse(a.window_start) - Date.parse(b.window_start))[0];
  const opened = incidents.filter((item) => after(item.started_at))
    .sort((a, b) => Date.parse(a.started_at) - Date.parse(b.started_at))[0];
  // Correlation may add the run's deviation to an incident that was already open (same rule as experimentSteps).
  const incident = opened ?? (first ? incidents.filter((item) => !after(item.started_at) && Date.parse(item.last_seen_at) >= Date.parse(first.window_start))
    .sort((a, b) => Date.parse(b.started_at) - Date.parse(a.started_at))[0] : undefined);
  if (!first && !incident) return null;
  const seenAt = first ? Date.parse(first.window_start) + WINDOW_MS : Date.parse(opened!.started_at);
  const delay = Math.max(0, seenAt - started);
  if (incident) {
    return {
      experimentId: fault.id, kind: "incident",
      text: copy().caught(fault.service, delayText(delay)),
      to: `/olaylar/${incident.id}`, linkLabel: copy().toIncident,
    };
  }
  return {
    experimentId: fault.id, kind: "deviation",
    text: copy().seen(fault.service),
    to: "/deneyler", linkLabel: copy().toExperiment,
  };
}
