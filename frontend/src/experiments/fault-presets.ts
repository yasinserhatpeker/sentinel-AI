/**
 * Experiment presets. Each fault has exactly one parameter; severity picks a fixed value
 * inside the server's bounds (backend/sentinel/faults/orchestration.py). The server still validates.
 */
import { defineCopy } from "../i18n";

export type FaultSeverity = "light" | "medium" | "strong";
export type FaultParameter = "delay_ms" | "error_probability" | "burn_ms" | "query_count" | "memory_mb";

const copy = defineCopy({
  tr: {
    severity: { light: "Hafif", medium: "Orta", strong: "Güçlü" } as Record<FaultSeverity, string>,
    minutes: (count: number) => `${count} dk`,
    hints: {
      high_latency: "İsteklere gecikme ekler",
      error_burst: "İsteklerin bir kısmı hatayla döner",
      database_slowdown: "Sorgular geç döner",
      queue_backlog: "İşler sırada bekler",
      cpu_spike: "İşlemci gerçekten çalıştırılır",
      database_load: "Ek salt okunur sorgular çalışır",
      memory_pressure: "Bellekte alan ayrılır",
      task_failure: "Arka plan işleri başarısız olur",
    } as Record<string, string>,
  },
  en: {
    severity: { light: "Light", medium: "Medium", strong: "Strong" },
    minutes: (count: number) => `${count} min`,
    hints: {
      high_latency: "Adds a delay to requests",
      error_burst: "Some requests return an error",
      database_slowdown: "Queries come back late",
      queue_backlog: "Jobs wait in the queue",
      cpu_spike: "Puts real load on the CPU",
      database_load: "Runs extra read-only queries",
      memory_pressure: "Holds extra memory",
      task_failure: "Background jobs fail",
    },
  },
});

export const SEVERITY_OPTIONS: Array<{ value: FaultSeverity; readonly label: string }> = (["light", "medium", "strong"] as const).map((value) => ({
  value,
  get label() { return copy().severity[value]; },
}));

export const DURATION_OPTIONS: Array<{ seconds: number; readonly label: string }> = [60, 300, 600].map((seconds) => ({
  seconds,
  get label() { return copy().minutes(seconds / 60); },
}));

const PARAMETER_PRESETS: Record<FaultParameter, Record<FaultSeverity, number>> = {
  delay_ms: { light: 300, medium: 1200, strong: 3000 },
  error_probability: { light: 0.1, medium: 0.3, strong: 0.6 },
  burn_ms: { light: 200, medium: 500, strong: 900 },
  query_count: { light: 20, medium: 50, strong: 90 },
  memory_mb: { light: 16, medium: 32, strong: 56 },
};

export interface FaultOption {
  type: string;
  readonly hint: string;
  parameter: FaultParameter;
}

/** A service the demo system declares for experiments, with the faults it accepts. */
export interface FaultTarget { service: string; fault_types: string[] }

export const FAULT_OPTIONS: FaultOption[] = [
  { type: "high_latency", get hint() { return copy().hints["high_latency"]!; }, parameter: "delay_ms" },
  { type: "error_burst", get hint() { return copy().hints["error_burst"]!; }, parameter: "error_probability" },
  { type: "database_slowdown", get hint() { return copy().hints["database_slowdown"]!; }, parameter: "delay_ms" },
  { type: "queue_backlog", get hint() { return copy().hints["queue_backlog"]!; }, parameter: "delay_ms" },
  { type: "cpu_spike", get hint() { return copy().hints["cpu_spike"]!; }, parameter: "burn_ms" },
  { type: "database_load", get hint() { return copy().hints["database_load"]!; }, parameter: "query_count" },
  { type: "memory_pressure", get hint() { return copy().hints["memory_pressure"]!; }, parameter: "memory_mb" },
  { type: "task_failure", get hint() { return copy().hints["task_failure"]!; }, parameter: "error_probability" },
];

export function faultOption(type: string): FaultOption {
  return FAULT_OPTIONS.find((option) => option.type === type) ?? FAULT_OPTIONS[0]!;
}

/** Services that accept this fault, as the demo system declares them. */
export function allowedServices(type: string, targets: readonly FaultTarget[]): string[] {
  return targets.filter((target) => target.fault_types.includes(type)).map((target) => target.service);
}

/** Fault types at least one declared service accepts, in the fixed display order. */
export function availableFaults(targets: readonly FaultTarget[]): FaultOption[] {
  const offered = new Set(targets.flatMap((target) => target.fault_types));
  return FAULT_OPTIONS.filter((option) => offered.has(option.type));
}

export function presetParameters(type: string, severity: FaultSeverity): Record<string, number> {
  const option = faultOption(type);
  return { [option.parameter]: PARAMETER_PRESETS[option.parameter][severity] };
}
