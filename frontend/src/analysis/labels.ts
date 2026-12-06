import { defineCopy } from "../i18n";
import { faultRemainingSeconds } from "./state";
import type { FaultExperiment } from "./types";

const copy = defineCopy({
  tr: {
    errors: {
      validation_failed: "Gönderilen bilgiler geçerli değil",
      fault_duration_invalid: "Deney süresi 15 ile 600 saniye arasında olmalı",
      fault_experiment_conflict: "Bu serviste süren ya da toparlanan bir deney var",
      request_failed: "Sunucuya ulaşılamadı",
      not_found: "Kayıt bulunamadı",
    } as Record<string, string>,
    status: {
      pending: "bekliyor",
      active: "aktif",
      recovering: "toparlanıyor",
      completed: "tamamlandı",
      stopped: "durduruldu",
      failed: "başarısız",
    } as Record<string, string>,
    updating: "durum güncelleniyor",
    reusableIn: (seconds: number) => `${seconds} sn sonra yeniden kullanılabilir`,
    left: (seconds: number) => `${seconds} sn kaldı`,
  },
  en: {
    errors: {
      validation_failed: "The submitted details aren't valid",
      fault_duration_invalid: "The experiment must last between 15 and 600 seconds",
      fault_experiment_conflict: "This service already has an experiment running or recovering",
      request_failed: "Couldn't reach the server",
      not_found: "Record not found",
    },
    status: {
      pending: "waiting",
      active: "active",
      recovering: "recovering",
      completed: "completed",
      stopped: "stopped",
      failed: "failed",
    },
    updating: "updating status",
    reusableIn: (seconds: number) => `available again in ${seconds} s`,
    left: (seconds: number) => `${seconds} s left`,
  },
});

export function analysisErrorMessage(code: string) {
  return copy().errors[code] ?? code;
}

export function experimentStatusLabel(status: string) {
  return copy().status[status] ?? status;
}

export function faultCountdownLabel(experiment: FaultExperiment, now: number) {
  const remaining = faultRemainingSeconds(experiment, now);
  if (remaining === null) return "";
  if (remaining === 0) return copy().updating;
  return experiment.status === "recovering" ? copy().reusableIn(remaining) : copy().left(remaining);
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
