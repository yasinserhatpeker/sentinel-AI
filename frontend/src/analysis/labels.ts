import { faultRemainingSeconds } from "./state";
import type { FaultExperiment } from "./types";

export function analysisErrorMessage(code: string) {
  return ({
    validation_failed: "Gönderilen analiz parametreleri geçerli değil",
    fault_duration_invalid: "Deney süresi 15–600 saniye arasında tam sayı olmalıdır",
    fault_experiment_conflict: "Bu serviste aktif veya recovery döneminde bir fault bulunuyor",
    request_failed: "Analiz servisine ulaşılamadı",
    not_found: "Kayıt bulunamadı",
  } as Record<string, string>)[code] ?? code;
}

export function experimentStatusLabel(status: string) {
  return ({
    pending: "bekliyor",
    active: "aktif",
    recovering: "toparlanıyor",
    completed: "tamamlandı",
    stopped: "durduruldu",
    failed: "başarısız",
  } as Record<string, string>)[status] ?? status;
}

export function faultCountdownLabel(experiment: FaultExperiment, now: number) {
  const remaining = faultRemainingSeconds(experiment, now);
  if (remaining === null) return "";
  if (remaining === 0) return "durum güncelleniyor";
  return experiment.status === "recovering" ? `${remaining} sn sonra yeniden kullanılabilir` : `${remaining} sn kaldı`;
}

/** Technical fault names stay in English in every operator-facing string. */
export const FAULT_LABELS: Record<string, string> = {
  high_latency: "High latency",
  error_burst: "Error burst",
  database_slowdown: "Database slowdown",
  queue_backlog: "Queue backlog",
  cpu_spike: "CPU spike",
  database_load: "Database query load",
  memory_pressure: "Memory pressure",
  task_failure: "Task failure",
};

export function faultTypeLabel(type: string) {
  return FAULT_LABELS[type] ?? type;
}
