import { defineCopy, intlLocale } from "../i18n";
import type { IncidentDetail } from "./types";

const copy = defineCopy({
  tr: {
    status: {
      open: "Olay açık ve henüz kimse incelemeye almadı.",
      investigating: "Olay şu an inceleniyor.",
      resolved: "Olay çözüldü olarak kapatıldı.",
    } as Record<IncidentDetail["status"], string>,
    started: (service: string, time: string, critical: boolean) => `${service} servisinde saat ${time} civarında ${critical ? "kritik" : "uyarı düzeyinde"} bir sapma başladı.`,
    gathered: (minutes: number, count: number) => `${minutes} dakika içinde ${count} olağan dışı ölçüm bu olayda toplandı.`,
    reached: (others: string[]) => `Sapma bağlı ${others.length === 1 ? "servise" : "servislere"} de yansıdı (${others.join(", ")}).`,
    contained: "Başka bir servise yayıldığına dair işaret yok.",
  },
  en: {
    status: {
      open: "The incident is open and nobody has picked it up yet.",
      investigating: "The incident is being investigated.",
      resolved: "The incident was closed as resolved.",
    },
    started: (service: string, time: string, critical: boolean) => `A ${critical ? "critical" : "warning-level"} deviation started in ${service} around ${time}.`,
    gathered: (minutes: number, count: number) => `${count === 1 ? "1 unusual measurement was" : `${count} unusual measurements were`} grouped into this incident over ${minutes === 1 ? "1 minute" : `${minutes} minutes`}.`,
    reached: (others: string[]) => `The deviation also reached ${others.length === 1 ? "a connected service" : "connected services"} (${others.join(", ")}).`,
    contained: "There's no sign that it spread to another service.",
  },
});

const time = (value: string) => new Date(value).toLocaleTimeString(intlLocale(), { hour: "2-digit", minute: "2-digit" });

function minutesBetween(start: string, end: string) {
  return Math.max(1, Math.round((Date.parse(end) - Date.parse(start)) / 60_000));
}

/**
 * Plain "Ne oldu?" story built only from the incident record: where it started, how
 * many abnormal measurements, which services it reached, and its status. No LLM.
 */
export function incidentStory(incident: IncidentDetail): string[] {
  const others = incident.services.filter((service) => service !== incident.root_service);
  const t = copy();
  const sentences = [
    t.started(incident.root_service, time(incident.started_at), incident.severity === "critical"),
    t.gathered(minutesBetween(incident.started_at, incident.last_seen_at), incident.anomaly_count),
  ];
  sentences.push(others.length ? t.reached(others) : t.contained);
  sentences.push(t.status[incident.status]);
  return sentences;
}

/** Observed normal range: 10th–90th percentile of the values before the incident. */
export function observedRange(values: number[]): { low: number; high: number } | null {
  const sorted = values.filter((value) => Number.isFinite(value)).sort((a, b) => a - b);
  if (sorted.length < 5) return null;
  const pick = (fraction: number) => {
    const position = (sorted.length - 1) * fraction;
    const lower = Math.floor(position);
    const upper = Math.ceil(position);
    return sorted[lower]! + (sorted[upper]! - sorted[lower]!) * (position - lower);
  };
  return { low: pick(0.1), high: pick(0.9) };
}
