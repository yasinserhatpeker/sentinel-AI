import type { CurrentWorkspace, Plan } from "./types";

export const planLabels: Record<Plan, string> = { free: "Ücretsiz", premium: "Premium", enterprise: "Kurumsal" };

/** "2 / 3 servis", or "5 servis" when the plan has no limit. */
export function usageLabel(workspace: Pick<CurrentWorkspace, "service_count" | "service_limit">): string {
  return workspace.service_limit === null
    ? `${workspace.service_count} servis`
    : `${workspace.service_count} / ${workspace.service_limit} servis`;
}

/** Share of the plan in use, 0–1; null for an unlimited plan. */
export function usageShare(workspace: Pick<CurrentWorkspace, "service_count" | "service_limit">): number | null {
  if (workspace.service_limit === null || workspace.service_limit <= 0) return null;
  return Math.min(1, workspace.service_count / workspace.service_limit);
}

export function atLimit(workspace: Pick<CurrentWorkspace, "service_count" | "service_limit">): boolean {
  return workspace.service_limit !== null && workspace.service_count >= workspace.service_limit;
}

/** Turkish copy for project create and rename failures. */
export function projectMessage(code: string): string {
  if (code === "free_project_limit") return "Ücretsiz planda bir proje açabilirsiniz. Daha fazlası için ekibimizle görüşün.";
  if (code === "workspace_name_invalid") return "Proje adı 1 ile 96 karakter arasında olmalı.";
  if (code === "workspace_owner_required") return "Bu işlemi yalnızca proje sahibi yapabilir.";
  return "İşlem tamamlanamadı. Birazdan yeniden deneyin.";
}

/** Collector config for the setup page. The key is a placeholder and is never filled in. */
export function collectorSnippet(origin: string): string {
  return [
    "exporters:",
    "  otlphttp/sentinel:",
    `    endpoint: ${origin}/api/otlp`,
    "    headers:",
    "      Authorization: Bearer ${env:SENTINEL_INGEST_KEY}",
    "",
    "service:",
    "  pipelines:",
    "    traces:",
    "      exporters: [otlphttp/sentinel]",
    "    metrics:",
    "      exporters: [otlphttp/sentinel]",
  ].join("\n");
}

const signupMessages: Record<string, string> = {
  signup_email_taken: "Bu e-posta ile zaten bir hesap var. Giriş yapmayı deneyin.",
  signup_password_weak: "Parola en az 12 karakter olmalı, yaygın ya da yalnızca rakamdan oluşan bir parola seçmeyin.",
  signup_email_invalid: "Geçerli bir e-posta adresi yazın.",
  signup_fields_invalid: "Tüm alanları doldurun.",
  signup_throttled: "Çok fazla deneme yapıldı. Bir saat sonra tekrar deneyin.",
};

export function signupMessage(code: string): string {
  return signupMessages[code] ?? "Hesap şu an oluşturulamadı. Biraz sonra tekrar deneyin.";
}
