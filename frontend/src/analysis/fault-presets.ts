/**
 * Experiment presets. Each fault has exactly one parameter; severity picks a fixed value
 * inside the server's bounds (backend/demo/faults.py). The server still validates.
 */
export type FaultSeverity = "light" | "medium" | "strong";
export type FaultParameter = "delay_ms" | "error_probability" | "burn_ms" | "query_count" | "memory_mb";

export const SEVERITY_OPTIONS: Array<{ value: FaultSeverity; label: string }> = [
  { value: "light", label: "Hafif" },
  { value: "medium", label: "Orta" },
  { value: "strong", label: "Güçlü" },
];

export const DURATION_OPTIONS: Array<{ seconds: number; label: string }> = [
  { seconds: 60, label: "1 dk" },
  { seconds: 300, label: "5 dk" },
  { seconds: 600, label: "10 dk" },
];

const PARAMETER_PRESETS: Record<FaultParameter, Record<FaultSeverity, number>> = {
  delay_ms: { light: 300, medium: 1200, strong: 3000 },
  error_probability: { light: 0.1, medium: 0.3, strong: 0.6 },
  burn_ms: { light: 200, medium: 500, strong: 900 },
  query_count: { light: 20, medium: 50, strong: 90 },
  memory_mb: { light: 16, medium: 32, strong: 56 },
};

export interface FaultOption {
  type: string;
  hint: string;
  parameter: FaultParameter;
  /** Services the server accepts for this fault; null means every demo service. */
  services: string[] | null;
}

export const FAULT_OPTIONS: FaultOption[] = [
  { type: "high_latency", hint: "İsteklere gecikme ekler", parameter: "delay_ms", services: null },
  { type: "error_burst", hint: "İsteklerin bir kısmı hatayla döner", parameter: "error_probability", services: null },
  { type: "database_slowdown", hint: "Sorgular geç döner", parameter: "delay_ms", services: null },
  { type: "queue_backlog", hint: "İşler sırada bekler", parameter: "delay_ms", services: ["reporting-worker"] },
  { type: "cpu_spike", hint: "İşlemci gerçekten çalıştırılır", parameter: "burn_ms", services: null },
  { type: "database_load", hint: "Ek salt okunur sorgular çalışır", parameter: "query_count", services: ["inventory-api"] },
  { type: "memory_pressure", hint: "Bellekte alan ayrılır", parameter: "memory_mb", services: null },
  { type: "task_failure", hint: "Arka plan işleri başarısız olur", parameter: "error_probability", services: ["reporting-worker"] },
];

export function faultOption(type: string): FaultOption {
  return FAULT_OPTIONS.find((option) => option.type === type) ?? FAULT_OPTIONS[0]!;
}

export function allowedServices(type: string, services: readonly string[]): string[] {
  const only = faultOption(type).services;
  return only ? services.filter((service) => only.includes(service)) : [...services];
}

export function presetParameters(type: string, severity: FaultSeverity): Record<string, number> {
  const option = faultOption(type);
  return { [option.parameter]: PARAMETER_PRESETS[option.parameter][severity] };
}
