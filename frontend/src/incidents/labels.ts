import { defineCopy } from "../i18n";

const copy = defineCopy({
  tr: {
    errors: {
      validation_failed: "Gönderilen bilgiler geçerli değil",
      fault_duration_invalid: "Deney süresi 15 ile 600 saniye arasında olmalı",
      fault_experiment_conflict: "Bu serviste süren ya da toparlanan bir deney var",
      request_failed: "Sunucuya ulaşılamadı",
      not_found: "Kayıt bulunamadı",
    } as Record<string, string>,
  },
  en: {
    errors: {
      validation_failed: "The submitted details aren't valid",
      fault_duration_invalid: "The experiment must last between 15 and 600 seconds",
      fault_experiment_conflict: "This service already has an experiment running or recovering",
      request_failed: "Couldn't reach the server",
      not_found: "Record not found",
    },
  },
});

export function analysisErrorMessage(code: string) {
  return copy().errors[code] ?? code;
}
