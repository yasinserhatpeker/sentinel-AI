import { defineCopy, intlLocale } from "../i18n";
import type { RhythmBeat } from "./series";
import type { OverviewService, SystemOverviewResponse } from "./types";

const copy = defineCopy({
  tr: {
    roles: {
      "orders-api": "Siparişleri alır, ödemeye yollar",
      "payments-api": "Ödemeyi onaylar, stoğa haber verir",
      "inventory-api": "Stoğu ayırır ve düşer",
      "notifications-api": "Sipariş bildirimlerini gönderir",
      "reporting-worker": "Arka planda raporları hazırlar",
    } as Record<string, string>,
    deviating: "Sapma var", silent: "Veri gelmiyor", normal: "Normal",
    fault: "Kontrollü deney çalışıyor",
    lastReading: (at: string) => `Son ölçüm ${at}`,
    noReading: "Henüz ölçüm gelmedi",
    moreErrors: "Hatalar her zamankinden fazla",
    different: "Her zamankinden farklı davranıyor",
    calm: "Sakin, her zamanki ritminde",
    less: "Her zamankinden az", more: "Her zamankinden fazla", usual: "Her zamanki gibi",
    risingAt: (service: string) => `${service}'de artış`,
    noRise: "Artış yok",
    slowAt: (service: string) => `${service}'de yavaş`,
    traffic: "Trafik", errors: "Hatalar", latency: "Yanıt süresi", open: "Açık olay",
  },
  en: {
    roles: {
      "orders-api": "Takes orders and sends them to payment",
      "payments-api": "Approves payments and tells inventory",
      "inventory-api": "Reserves and reduces stock",
      "notifications-api": "Sends order notifications",
      "reporting-worker": "Prepares reports in the background",
    },
    deviating: "Deviating", silent: "No data", normal: "Normal",
    fault: "Controlled experiment running",
    lastReading: (at: string) => `Last reading ${at}`,
    noReading: "No measurements yet",
    moreErrors: "More errors than usual",
    different: "Behaving differently than usual",
    calm: "Calm, in its usual rhythm",
    less: "Lower than usual", more: "Higher than usual", usual: "As usual",
    risingAt: (service: string) => `Rising on ${service}`,
    noRise: "No rise",
    slowAt: (service: string) => `Slow on ${service}`,
    traffic: "Traffic", errors: "Errors", latency: "Response time", open: "Open incidents",
  },
});

/** Fixed role lines for the five local demo services; unknown services get none. */
export function serviceRole(service: string): string | null {
  return copy().roles[service] ?? null;
}

export type GlyphKind = "normal" | "slow" | "silent";

/** Status is always a glyph plus a word; colour is never the only signal. */
export const GLYPHS: Record<GlyphKind, { path: string; dashed: boolean }> = {
  normal: { path: "M0 7h5l1.5-3 2 7 2-9 1.5 5H18", dashed: false },
  slow: { path: "M0 8h4l2-7 2.5 10 2-6 1.5 3H18", dashed: false },
  silent: { path: "M0 6H18", dashed: true },
};

export function serviceGlyph(status: OverviewService["status"]): { kind: GlyphKind; label: string } {
  if (status === "degraded") return { kind: "slow", label: copy().deviating };
  if (status === "unknown") return { kind: "silent", label: copy().silent };
  return { kind: "normal", label: copy().normal };
}

const clock = (value: string) => new Date(value).toLocaleString(intlLocale(), { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });

/** One plain line under a service card. Uses only overview fields; nothing invented. */
export function serviceNote(service: OverviewService, silent: boolean): string {
  const t = copy();
  if (service.fault) return t.fault;
  if (service.status === "unknown" || silent) return service.last_window ? t.lastReading(clock(service.last_window)) : t.noReading;
  if (service.status === "degraded") return (service.error_rate_percent ?? 0) >= 1 ? t.moreErrors : t.different;
  return t.calm;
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
  const t = copy();
  const values = beats.flatMap((beat) => (beat.value === null ? [] : [beat.value]));
  let traffic = "—";
  let trafficWarn = false;
  if (beats.length && !values.length) traffic = t.silent;
  else if (values.length) {
    const sorted = [...values].sort((a, b) => a - b);
    const median = sorted[Math.floor(sorted.length / 2)]!;
    const recent = beats.slice(-15).flatMap((beat) => (beat.value === null ? [] : [beat.value]));
    const recentAverage = recent.length ? recent.reduce((sum, value) => sum + value, 0) / recent.length : 0;
    const ratio = median > 0 ? recentAverage / median : 1;
    traffic = ratio < 0.5 ? t.less : ratio > 1.5 ? t.more : t.usual;
    trafficWarn = traffic !== t.usual;
  }

  const services = overview?.services ?? [];
  const erroring = services
    .filter((item) => item.status === "degraded" && (item.error_rate_percent ?? 0) >= 1)
    .sort((a, b) => (b.error_rate_percent ?? 0) - (a.error_rate_percent ?? 0))[0];
  const errors = erroring ? t.risingAt(erroring.service) : services.some((item) => item.error_rate_percent !== null) ? t.noRise : "—";

  const slowest = overview?.slowest_service ?? null;
  const slowDegraded = slowest ? services.find((item) => item.service === slowest.service && item.status === "degraded") : undefined;
  const latency = slowDegraded ? t.slowAt(slowDegraded.service) : services.some((item) => item.p95_latency_ms !== null) ? t.normal : "—";

  const open = overview?.open_incidents;
  return [
    { label: t.traffic, value: traffic, warn: trafficWarn },
    { label: t.errors, value: errors, warn: Boolean(erroring) },
    { label: t.latency, value: latency, warn: Boolean(slowDegraded) },
    { label: t.open, value: open === null || open === undefined ? "—" : String(open), warn: false },
  ];
}
