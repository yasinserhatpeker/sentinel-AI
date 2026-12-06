import { defineCopy } from "../i18n";
import type { SystemOverviewResponse } from "./types";

export type OwlTone = "calm" | "alert" | "quiet" | "unknown";

export interface OwlStatus {
  tone: OwlTone;
  sentence: string;
}

function names(list: string[], and: string): string {
  if (list.length <= 1) return list[0] ?? "";
  return `${list.slice(0, -1).join(", ")} ${and} ${list.at(-1)}`;
}

const copy = defineCopy({
  tr: {
    error: "Şu an sistemin durumuna ulaşamıyorum. Bağlantı düzelince yeniden bakacağım.",
    loading: "Servisleri kontrol ediyorum…",
    unknown: "Sistemin durumunu henüz bilmiyorum.",
    empty: "Henüz izlenen bir servis yok. Ölçüm gelmeye başlayınca burada göreceksiniz.",
    allSilent: "Son 15 dakikadır hiçbir servisten ölçüm gelmiyor. Önce veri akışını kontrol edin.",
    incidents: (count: number, degraded: string[]) => `${count} açık olay incelemenizi bekliyor${degraded.length ? ` ve ${names(degraded, "ve")} ${degraded.length > 1 ? "servislerinde" : "servisinde"} sapma sürüyor` : ""}.`,
    degraded: (list: string[]) => `${names(list, "ve")} ${list.length > 1 ? "servislerinde" : "servisinde"} olağan dışı bir değişim var. Diğer servisler normal ritminde.`,
    someSilent: (list: string[]) => `Servisler normal görünüyor, ancak ${names(list, "ve")} ${list.length > 1 ? "servislerinden" : "servisinden"} ölçüm gelmiyor.`,
    calm: (count: number) => `Her şey yolunda: ${count} servisin hepsi normal ritminde çalışıyor.`,
  },
  en: {
    error: "I can't reach the system's status right now. I'll check again once the connection is back.",
    loading: "Checking your services…",
    unknown: "I don't know the system's status yet.",
    empty: "No services are being watched yet. You'll see them here once measurements start coming in.",
    allSilent: "No service has sent measurements for 15 minutes. Check the data flow first.",
    incidents: (count: number, degraded: string[]) => `${count === 1 ? "1 open incident is" : `${count} open incidents are`} waiting for you${degraded.length ? `, and ${names(degraded, "and")} ${degraded.length > 1 ? "are" : "is"} still deviating` : ""}.`,
    degraded: (list: string[]) => `Something unusual is going on in ${names(list, "and")}. The other services are in their normal rhythm.`,
    someSilent: (list: string[]) => `Services look normal, but ${names(list, "and")} ${list.length > 1 ? "aren't" : "isn't"} sending measurements.`,
    calm: (count: number) => (count === 1 ? "All good. Your service is running in its normal rhythm." : `All good. All ${count} services are running in their normal rhythm.`),
  },
});

/**
 * The owl's one sentence about the whole system. Deterministic rules, never an LLM:
 * request failed → loading → no services → all silent → open incidents → degraded
 * services → some silent → healthy.
 */
export function owlStatus(input: { overview: SystemOverviewResponse | null; loading: boolean; error: string }): OwlStatus {
  const { overview, loading, error } = input;
  const t = copy();
  if (error) return { tone: "unknown", sentence: t.error };
  if (!overview) return { tone: "unknown", sentence: loading ? t.loading : t.unknown };
  const services = overview.services;
  if (!services.length) return { tone: "quiet", sentence: t.empty };
  const silent = services.filter((item) => item.status === "unknown").map((item) => item.service);
  const degraded = services.filter((item) => item.status === "degraded").map((item) => item.service);
  if (silent.length === services.length) return { tone: "quiet", sentence: t.allSilent };
  const incidents = overview.open_incidents ?? 0;
  if (incidents > 0) return { tone: "alert", sentence: t.incidents(incidents, degraded) };
  if (degraded.length) return { tone: "alert", sentence: t.degraded(degraded) };
  if (silent.length) return { tone: "quiet", sentence: t.someSilent(silent) };
  return { tone: "calm", sentence: t.calm(services.length) };
}
