import { defineCopy } from "../i18n";
import type { FaultExperiment, Severity } from "./types";

const copy = defineCopy({
  tr: {
    severity: { normal: "Normal", warning: "Uyarı", critical: "Kritik" } as Record<Severity, string>,
    features: {
      request_count: "İstek sayısı",
      error_rate: "Hata oranı",
      latency_p95_ms: "Yanıt süresi (p95)",
      cpu_average: "Ortalama CPU",
      db_query_p95_ms: "Sorgu süresi (p95)",
      queue_depth_max: "En uzun kuyruk",
      queue_oldest_age_max_seconds: "Kuyrukta en uzun bekleme",
    } as Record<string, string>,
    featureId: "Ölçüm kaydı",
    featureSchema: "Ölçüm şeması sürümü",
    notMeasured: "Ölçülmedi",
    seconds: "sn",
    outlier: "Ölçümlerin birlikte oluşturduğu desen servisin alışılmış davranışının dışında kaldı.",
    noHistory: "Karşılaştırma için henüz yeterli geçmiş yok.",
    fewObservations: "Karşılaştırılabilir ölçüm yetersiz.",
    critical: (metric: string) => `${metric} kritik eşiği aştı.`,
    warning: (metric: string) => `${metric} uyarı eşiğini aştı.`,
    high: (metric: string) => `${metric} son dönemdeki değerlerine göre olağandan yüksek.`,
  },
  en: {
    severity: { normal: "Normal", warning: "Warning", critical: "Critical" },
    features: {
      request_count: "Requests",
      error_rate: "Error rate",
      latency_p95_ms: "Response time (p95)",
      cpu_average: "Average CPU",
      db_query_p95_ms: "Query time (p95)",
      queue_depth_max: "Longest queue",
      queue_oldest_age_max_seconds: "Longest wait in queue",
    },
    featureId: "Measurement record",
    featureSchema: "Measurement schema version",
    notMeasured: "Not measured",
    seconds: "s",
    outlier: "The measurements together formed a pattern outside the service's usual behavior.",
    noHistory: "Not enough history to compare yet.",
    fewObservations: "Not enough comparable measurements.",
    critical: (metric: string) => `${metric} crossed the critical threshold.`,
    warning: (metric: string) => `${metric} crossed the warning threshold.`,
    high: (metric: string) => `${metric} is higher than its recent values.`,
  },
});

export function severityLabel(severity: Severity): string {
  return copy().severity[severity];
}

export function detectorLabel(detector: string): string {
  return ({
    static_threshold: "Static Threshold",
    median_mad: "Median/MAD",
    isolation_forest: "Isolation Forest",
  } as Record<string, string>)[detector] ?? detector.replaceAll("_", " ");
}

export function evidenceLabel(field: string): string {
  return ({
    feature_id: copy().featureId,
    feature_schema_version: copy().featureSchema,
    ...copy().features,
  } as Record<string, string>)[field] ?? field.replaceAll("_", " ");
}

export function evidenceValue(field: string, value: number | string | null): string {
  if (value === null || value === undefined) return copy().notMeasured;
  if (field === "error_rate" && typeof value === "number") return `${(value * 100).toFixed(2)}%`;
  if (["latency_p95_ms", "db_query_p95_ms"].includes(field) && typeof value === "number") return `${value.toFixed(1)} ms`;
  if (field === "cpu_average" && typeof value === "number") return `${value.toFixed(1)}%`;
  if (field === "queue_oldest_age_max_seconds" && typeof value === "number") return `${value.toFixed(0)} ${copy().seconds}`;
  if (typeof value === "number") return Number.isInteger(value) ? value.toString() : value.toFixed(3);
  return value;
}

export function reasonLabel(reason: string): string {
  if (reason === "isolation_forest.outlier") return copy().outlier;
  if (reason === "median_mad.insufficient_history") return copy().noHistory;
  if (reason === "median_mad.insufficient_observations") return copy().fewObservations;
  const parts = reason.split(".");
  const field = parts.at(-2);
  const level = parts.at(-1);
  if (field) {
    const metric = copy().features[field] ?? field.replaceAll("_", " ");
    if (level === "critical") return copy().critical(metric);
    if (level === "warning") return copy().warning(metric);
    if (level === "high") return copy().high(metric);
  }
  return reason.replaceAll("_", " ");
}

export function faultRemainingSeconds(experiment: FaultExperiment, now = Date.now()): number | null {
  const deadline = experiment.status === "recovering" ? experiment.recovery_until : experiment.expires_at;
  if (!deadline || !["active", "recovering"].includes(experiment.status)) return null;
  return Math.max(0, Math.ceil((new Date(deadline).getTime() - now) / 1000));
}

export function activeFaults(experiments: FaultExperiment[], now = Date.now()): FaultExperiment[] {
  return experiments.filter((item) => {
    if (["pending", "active"].includes(item.status)) return true;
    if (item.status !== "recovering") return false;
    return faultRemainingSeconds(item, now) !== 0;
  });
}

export function percentage(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

export function normalizedFaultDuration(value: unknown): number | null {
  if (value === "" || value === null || value === undefined) return null;
  const duration = Number(value);
  return Number.isInteger(duration) && duration >= 15 && duration <= 600 ? duration : null;
}
