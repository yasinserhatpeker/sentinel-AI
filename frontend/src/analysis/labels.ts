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

export function faultTypeLabel(type: string) {
  return ({ high_latency: "yüksek gecikme", error_burst: "hata patlaması", database_slowdown: "veritabanı yavaşlaması", queue_backlog: "kuyruk birikmesi", cpu_spike: "işlemci yükü", database_load: "veritabanı sorgu yükü", memory_pressure: "bellek baskısı", task_failure: "görev hatası" } as Record<string, string>)[type] ?? type;
}
