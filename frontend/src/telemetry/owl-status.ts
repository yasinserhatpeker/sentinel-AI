import type { SystemOverviewResponse } from "./types";

export type OwlTone = "calm" | "alert" | "quiet" | "unknown";

export interface OwlStatus {
  tone: OwlTone;
  sentence: string;
}

function names(list: string[]): string {
  if (list.length <= 1) return list[0] ?? "";
  if (list.length === 2) return `${list[0]} ve ${list[1]}`;
  return `${list.slice(0, -1).join(", ")} ve ${list.at(-1)}`;
}

/**
 * The owl's one sentence about the whole system. Deterministic rules, never an LLM:
 * request failed → loading → no services → all silent → open incidents → degraded
 * services → some silent → healthy.
 */
export function owlStatus(input: { overview: SystemOverviewResponse | null; loading: boolean; error: string }): OwlStatus {
  const { overview, loading, error } = input;
  if (error) return { tone: "unknown", sentence: "Şu an sistemin durumuna ulaşamıyorum; bağlantı düzelince yeniden bakacağım." };
  if (!overview) return { tone: "unknown", sentence: loading ? "Servisleri kontrol ediyorum…" : "Sistemin durumunu henüz bilmiyorum." };
  const services = overview.services;
  if (!services.length) return { tone: "quiet", sentence: "Henüz izlenen bir servis yok; ölçüm gelmeye başlayınca burada göreceksiniz." };
  const silent = services.filter((item) => item.status === "unknown").map((item) => item.service);
  const degraded = services.filter((item) => item.status === "degraded").map((item) => item.service);
  if (silent.length === services.length) return { tone: "quiet", sentence: "Son 15 dakikadır hiçbir servisten ölçüm gelmiyor; önce veri akışını kontrol edin." };
  const incidents = overview.open_incidents ?? 0;
  if (incidents > 0) {
    const where = degraded.length ? ` ve ${names(degraded)} ${degraded.length > 1 ? "servislerinde" : "servisinde"} sapma sürüyor` : "";
    return { tone: "alert", sentence: `${incidents} açık olay incelemenizi bekliyor${where}.` };
  }
  if (degraded.length) return { tone: "alert", sentence: `${names(degraded)} ${degraded.length > 1 ? "servislerinde" : "servisinde"} olağan dışı bir değişim var; diğer servisler normal ritminde.` };
  if (silent.length) return { tone: "quiet", sentence: `Servisler normal görünüyor, ancak ${names(silent)} ${silent.length > 1 ? "servislerinden" : "servisinden"} ölçüm gelmiyor.` };
  return { tone: "calm", sentence: `Her şey yolunda: ${services.length} servisin hepsi normal ritminde çalışıyor.` };
}
