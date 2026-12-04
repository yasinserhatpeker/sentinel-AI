import type { IncidentDetail } from "./types";

const statusPhrase: Record<IncidentDetail["status"], string> = {
  open: "Olay açık ve henüz kimse incelemeye almadı.",
  investigating: "Olay şu an inceleniyor.",
  resolved: "Olay çözüldü olarak kapatıldı.",
};

const time = (value: string) => new Date(value).toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });

function minutesBetween(start: string, end: string) {
  return Math.max(1, Math.round((Date.parse(end) - Date.parse(start)) / 60_000));
}

/**
 * Plain "Ne oldu?" story built only from the incident record: where it started, how
 * many abnormal measurements, which services it reached, and its status. No LLM.
 */
export function incidentStory(incident: IncidentDetail): string[] {
  const others = incident.services.filter((service) => service !== incident.root_service);
  const severity = incident.severity === "critical" ? "kritik" : "uyarı düzeyinde";
  const sentences = [
    `${incident.root_service} servisinde saat ${time(incident.started_at)} civarında ${severity} bir sapma başladı.`,
    `${minutesBetween(incident.started_at, incident.last_seen_at)} dakika içinde ${incident.anomaly_count} olağan dışı ölçüm bu olayda toplandı.`,
  ];
  if (others.length) sentences.push(`Sapma bağlı ${others.length === 1 ? "servise" : "servislere"} de yansıdı: ${others.join(", ")}.`);
  else sentences.push("Başka bir servise yayıldığına dair işaret yok.");
  sentences.push(statusPhrase[incident.status]);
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
