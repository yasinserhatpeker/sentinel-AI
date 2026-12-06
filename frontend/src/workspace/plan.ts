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

/** How the services reach Sentinel on the Kurulum page. */
export type ConnectionMode = "direct" | "compose" | "collector";
export const DEFAULT_ENVIRONMENT = "production";
const KEY_PLACEHOLDER = "ANAHTARINIZ";

/** The only line that may carry a fresh key: an environment variable, never a config body. */
export function keyLine(secret?: string | null, style: "shell" | "dotenv" = "shell"): string {
  const value = secret || KEY_PLACEHOLDER;
  return style === "shell" ? `export SENTINEL_INGEST_KEY=${value}` : `SENTINEL_INGEST_KEY=${value}`;
}

/** Standard SDK variables: the service sends straight to Sentinel, no extra program. */
export function directSnippet(origin: string, secret?: string | null): string {
  return [
    keyLine(secret),
    "export OTEL_SERVICE_NAME=orders-api",
    `export OTEL_EXPORTER_OTLP_ENDPOINT=${origin}/api/otlp`,
    "export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf",
    'export OTEL_EXPORTER_OTLP_HEADERS="Authorization=Bearer%20${SENTINEL_INGEST_KEY}"',
    `export OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=${DEFAULT_ENVIRONMENT}`,
    "export OTEL_TRACES_EXPORTER=otlp",
    "export OTEL_METRICS_EXPORTER=none",
    "export OTEL_LOGS_EXPORTER=none",
  ].join("\n");
}

/** A Compose service that receives from your services and forwards to Sentinel. */
export function composeServiceSnippet(): string {
  return [
    "services:",
    "  sentinel-collector:",
    "    image: otel/opentelemetry-collector-contrib:0.141.0",
    '    command: ["--config=/etc/sentinel/collector.yaml"]',
    "    env_file: .env",
    "    volumes:",
    "      - ./sentinel-collector.yaml:/etc/sentinel/collector.yaml:ro",
    "    ports:",
    '      - "4318:4318"',
  ].join("\n");
}

/** Shared tail of both Collector configs: the environment default and the Sentinel exporter. */
function sentinelExport(origin: string): string[] {
  return [
    "processors:",
    "  resource/sentinel:",
    "    attributes:",
    "      - key: deployment.environment.name",
    `        value: ${DEFAULT_ENVIRONMENT}`,
    "        action: insert",
    "",
    "exporters:",
    "  otlphttp/sentinel:",
    `    endpoint: ${origin}/api/otlp`,
    "    headers:",
    "      Authorization: Bearer ${env:SENTINEL_INGEST_KEY}",
  ];
}

/** The full config for the Compose choice: receive OTLP, forward traces and metrics. */
export function composeConfigSnippet(origin: string): string {
  return [
    "receivers:",
    "  otlp:",
    "    protocols:",
    "      http:",
    "        endpoint: 0.0.0.0:4318",
    "",
    ...sentinelExport(origin),
    "",
    "service:",
    "  pipelines:",
    "    traces:",
    "      receivers: [otlp]",
    "      processors: [resource/sentinel]",
    "      exporters: [otlphttp/sentinel]",
    "    metrics:",
    "      receivers: [otlp]",
    "      processors: [resource/sentinel]",
    "      exporters: [otlphttp/sentinel]",
  ].join("\n");
}

/** For an existing Collector: add these parts to the pipelines you already have. */
export function collectorSnippet(origin: string): string {
  return [
    ...sentinelExport(origin),
    "",
    "service:",
    "  pipelines:",
    "    traces:",
    "      processors: [resource/sentinel]",
    "      exporters: [otlphttp/sentinel]",
    "    metrics:",
    "      processors: [resource/sentinel]",
    "      exporters: [otlphttp/sentinel]",
  ].join("\n");
}

const signupMessages: Record<"tr" | "en", Record<string, string>> = {
  tr: {
    signup_email_taken: "Bu e-posta ile zaten bir hesap var. Giriş yapmayı deneyin.",
    signup_password_weak: "Parola en az 12 karakter olmalı, yaygın ya da yalnızca rakamdan oluşan bir parola seçmeyin.",
    signup_email_invalid: "Geçerli bir e-posta adresi yazın.",
    signup_fields_invalid: "Tüm alanları doldurun.",
    signup_throttled: "Çok fazla deneme yapıldı. Bir saat sonra tekrar deneyin.",
    fallback: "Hesap şu an oluşturulamadı. Biraz sonra tekrar deneyin.",
  },
  en: {
    signup_email_taken: "An account with this email already exists. Try signing in.",
    signup_password_weak: "Use at least 12 characters, and avoid common or numbers-only passwords.",
    signup_email_invalid: "Enter a valid email address.",
    signup_fields_invalid: "Fill in all the fields.",
    signup_throttled: "Too many attempts. Try again in an hour.",
    fallback: "We couldn't create your account right now. Try again in a moment.",
  },
};

export function signupMessage(code: string, locale: "tr" | "en" = "tr"): string {
  const messages = signupMessages[locale];
  return (code !== "fallback" && messages[code]) || messages.fallback!;
}
