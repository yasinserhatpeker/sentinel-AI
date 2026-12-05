import type { AccountSummary, CurrentWorkspace, Plan } from "./types";

export const planLabels: Record<Plan, string> = { free: "Ücretsiz", premium: "Premium", enterprise: "Kurumsal" };

/** "5 servis". Plans differ only by project count, so services are never counted against a limit. */
export function usageLabel(workspace: Pick<CurrentWorkspace, "service_count">): string {
  return `${workspace.service_count} servis`;
}

/** Share of the plan in use, 0–1; null for an unlimited plan. */

/** Turkish copy for project create and rename failures. */
/** The upgrade request goes through the contact form until there is a payment flow. */
export const UPGRADE_PATH = "/contact?interest=monitoring";
export const CONTACT_PATH = "/contact";

/** "1 / 1 proje", or "4 proje" when the plan has no limit. */
export function projectUsageLabel(account: Pick<AccountSummary, "project_count" | "project_limit">): string {
  return account.project_limit === null ? `${account.project_count} proje` : `${account.project_count} / ${account.project_limit} proje`;
}

export function atProjectLimit(account: Pick<AccountSummary, "project_count" | "project_limit"> | null): boolean {
  return Boolean(account && account.project_limit !== null && account.project_count >= account.project_limit);
}

/** What to say, and where to send the user, when they cannot open another project. */
export function projectLimitOffer(plan: Plan): { message: string; action: string; to: string } {
  if (plan === "free") {
    return { message: "Ücretsiz planda bir proje açabilirsiniz. Daha fazla proje için Premium'a yükseltin.", action: "Premium'a yükseltin", to: UPGRADE_PATH };
  }
  return { message: "Premium planda beş proje açabilirsiniz. Daha fazlası için ekibimizle görüşün.", action: "Ekibimizle görüşün", to: CONTACT_PATH };
}

export function projectMessage(code: string): string {
  if (code === "project_limit_reached") return "Planınızdaki proje sınırına ulaştınız.";
  if (code === "workspace_name_invalid") return "Proje adı 1 ile 96 karakter arasında olmalı.";
  if (code === "workspace_owner_required") return "Bu işlemi yalnızca proje sahibi yapabilir.";
  return "İşlem tamamlanamadı. Birazdan yeniden deneyin.";
}

/** Collector config for the setup page. The key is a placeholder and is never filled in. */
/** One release from a CI step. The key comes from the environment, never from this page. */
export function deploymentSnippet(origin: string): string {
  return [
    `curl -X POST ${origin}/api/deployments/v1/ \\`,
    '  -H "Authorization: Bearer $SENTINEL_INGEST_KEY" \\',
    '  -H "Content-Type: application/json" \\',
    `  -d '{"schema_version":"deployment.v1","events":[{"event_id":"'"$(uuidgen)"'","deployed_at":"'"$(date -u +%Y-%m-%dT%H:%M:%SZ)"'","environment":"production","service":"orders-api","deployment_id":"v1.4.2"}]}'`,
  ].join("\n");
}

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
