import type { RhythmBeat } from "./series";
import type { OverviewService, SystemOverviewResponse } from "./types";

/** Fixed role lines for the five local demo services; unknown services get none. */
export const SERVICE_ROLES: Record<string, string> = {
  "orders-api": "Siparişleri alır, ödemeye yollar",
  "payments-api": "Ödemeyi onaylar, stoğa haber verir",
  "inventory-api": "Stoğu ayırır ve düşer",
  "notifications-api": "Sipariş bildirimlerini gönderir",
  "reporting-worker": "Arka planda raporları hazırlar",
};

export function serviceRole(service: string): string | null {
  return SERVICE_ROLES[service] ?? null;
}

export type GlyphKind = "normal" | "slow" | "silent";

/** Status is always a glyph plus a word; colour is never the only signal. */
export const GLYPHS: Record<GlyphKind, { path: string; dashed: boolean }> = {
  normal: { path: "M0 7h5l1.5-3 2 7 2-9 1.5 5H18", dashed: false },
  slow: { path: "M0 8h4l2-7 2.5 10 2-6 1.5 3H18", dashed: false },
  silent: { path: "M0 6H18", dashed: true },
};

export function serviceGlyph(status: OverviewService["status"]): { kind: GlyphKind; label: string } {
  if (status === "degraded") return { kind: "slow", label: "Sapma var" };
  if (status === "unknown") return { kind: "silent", label: "Veri gelmiyor" };
  return { kind: "normal", label: "Normal" };
}

const clock = (value: string) => new Date(value).toLocaleString("tr-TR", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });

/** One plain line under a service card. Uses only overview fields; nothing invented. */
export function serviceNote(service: OverviewService, silent: boolean): string {
  if (service.fault) return "Kontrollü deney çalışıyor";
  if (service.status === "unknown" || silent) return service.last_window ? `Son ölçüm ${clock(service.last_window)}` : "Henüz ölçüm gelmedi";
  if (service.status === "degraded") {
    if ((service.error_rate_percent ?? 0) >= 1) return "Hatalar her zamankinden fazla";
    return "Her zamankinden farklı davranıyor";
  }
  return "Sakin, her zamanki ritminde";
}

export interface RhythmLabel { label: string; value: string; warn: boolean }

/**
 * Qualitative row under the rhythm band. Rules:
 * - Trafik: last 15 min average vs. the hour's median of buckets with data:
 *   below 50 % "Her zamankinden az", above 150 % "Her zamankinden fazla", otherwise
 *   "Her zamanki gibi"; no data at all "Veri gelmiyor".
 * - Hatalar: a degraded service with error_rate_percent ≥ 1 → "<service>'de artış";
 *   otherwise "Artış yok"; no known error rate → "—".
 * - Yanıt süresi: slowest_service, when that service is degraded → "<service>'de yavaş";
 *   otherwise "Normal"; no latency data → "—".
 * - Açık olay: open_incidents, "—" while unknown.
 */
export function rhythmLabels(overview: SystemOverviewResponse | null, beats: RhythmBeat[]): RhythmLabel[] {
  const values = beats.flatMap((beat) => (beat.value === null ? [] : [beat.value]));
  let traffic = "—";
  let trafficWarn = false;
  if (beats.length && !values.length) traffic = "Veri gelmiyor";
  else if (values.length) {
    const sorted = [...values].sort((a, b) => a - b);
    const median = sorted[Math.floor(sorted.length / 2)]!;
    const recent = beats.slice(-15).flatMap((beat) => (beat.value === null ? [] : [beat.value]));
    const recentAverage = recent.length ? recent.reduce((sum, value) => sum + value, 0) / recent.length : 0;
    const ratio = median > 0 ? recentAverage / median : 1;
    traffic = ratio < 0.5 ? "Her zamankinden az" : ratio > 1.5 ? "Her zamankinden fazla" : "Her zamanki gibi";
    trafficWarn = traffic !== "Her zamanki gibi";
  }

  const services = overview?.services ?? [];
  const erroring = services
    .filter((item) => item.status === "degraded" && (item.error_rate_percent ?? 0) >= 1)
    .sort((a, b) => (b.error_rate_percent ?? 0) - (a.error_rate_percent ?? 0))[0];
  const errors = erroring ? `${erroring.service}'de artış` : services.some((item) => item.error_rate_percent !== null) ? "Artış yok" : "—";

  const slowest = overview?.slowest_service ?? null;
  const slowDegraded = slowest ? services.find((item) => item.service === slowest.service && item.status === "degraded") : undefined;
  const latency = slowDegraded ? `${slowDegraded.service}'de yavaş` : services.some((item) => item.p95_latency_ms !== null) ? "Normal" : "—";

  const open = overview?.open_incidents;
  return [
    { label: "Trafik", value: traffic, warn: trafficWarn },
    { label: "Hatalar", value: errors, warn: Boolean(erroring) },
    { label: "Yanıt süresi", value: latency, warn: Boolean(slowDegraded) },
    { label: "Açık olay", value: open === null || open === undefined ? "—" : String(open), warn: false },
  ];
}
