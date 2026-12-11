import { defineCopy, locale } from "../i18n";
import type { AccountSummary, CurrentWorkspace, Plan } from "./types";

const copy = defineCopy({
  tr: {
    plans: { free: "Ücretsiz", premium: "Premium", enterprise: "Kurumsal" } as Record<Plan, string>,
    services: (count: number) => `${count} servis`,
    projects: (count: number) => `${count} proje`,
    projectsOf: (count: number, limit: number) => `${count} / ${limit} proje`,
    freeLimit: "Ücretsiz planda bir proje açabilirsiniz. Daha fazla proje için Premium'a yükseltin.",
    upgrade: "Premium'a yükseltin",
    premiumLimit: "Premium planda beş proje açabilirsiniz. Daha fazlası için ekibimizle görüşün.",
    talk: "Ekibimizle görüşün",
    limitReached: "Planınızdaki proje sınırına ulaştınız.",
    nameInvalid: "Proje adı 1 ile 96 karakter arasında olmalı.",
    ownerRequired: "Rolünüz bu işlem için yetkili değil.",
    failed: "İşlem tamamlanamadı. Birazdan yeniden deneyin.",
    keyPlaceholder: "ANAHTARINIZ",
  },
  en: {
    plans: { free: "Free", premium: "Premium", enterprise: "Enterprise" },
    services: (count: number) => (count === 1 ? "1 service" : `${count} services`),
    projects: (count: number) => (count === 1 ? "1 project" : `${count} projects`),
    projectsOf: (count: number, limit: number) => `${count} / ${limit} ${limit === 1 ? "project" : "projects"}`,
    freeLimit: "The Free plan includes one project. Upgrade to Premium for more.",
    upgrade: "Upgrade to Premium",
    premiumLimit: "The Premium plan includes five projects. Talk to our team for more.",
    talk: "Talk to our team",
    limitReached: "You've reached your plan's project limit.",
    nameInvalid: "Project names must be 1 to 96 characters long.",
    ownerRequired: "Your role does not allow this.",
    failed: "That didn't work. Try again in a moment.",
    keyPlaceholder: "YOUR_KEY",
  },
});

export const planLabels: Record<Plan, string> = {
  get free() { return copy().plans.free; },
  get premium() { return copy().plans.premium; },
  get enterprise() { return copy().plans.enterprise; },
};

/** "5 servis". Plans differ only by project count, so services are never counted against a limit. */
export function usageLabel(workspace: Pick<CurrentWorkspace, "service_count">): string {
  return copy().services(workspace.service_count);
}

/** Share of the plan in use, 0–1; null for an unlimited plan. */

/** The upgrade request goes through the contact form until there is a payment flow. */
export const UPGRADE_PATH = "/contact?interest=monitoring";
export const CONTACT_PATH = "/contact";

/** "1 / 1 proje", or "4 proje" when the plan has no limit. */
export function projectUsageLabel(account: Pick<AccountSummary, "project_count" | "project_limit">): string {
  return account.project_limit === null ? copy().projects(account.project_count) : copy().projectsOf(account.project_count, account.project_limit);
}

export function atProjectLimit(account: Pick<AccountSummary, "project_count" | "project_limit"> | null): boolean {
  return Boolean(account && account.project_limit !== null && account.project_count >= account.project_limit);
}

/** What to say, and where to send the user, when they cannot open another project. */
export function projectLimitOffer(plan: Plan): { message: string; action: string; to: string } {
  if (plan === "free") {
    return { message: copy().freeLimit, action: copy().upgrade, to: UPGRADE_PATH };
  }
  return { message: copy().premiumLimit, action: copy().talk, to: CONTACT_PATH };
}

export function projectMessage(code: string): string {
  if (code === "project_limit_reached") return copy().limitReached;
  if (code === "workspace_name_invalid") return copy().nameInvalid;
  if (code === "workspace_owner_required" || code === "workspace_role_forbidden") return copy().ownerRequired;
  return copy().failed;
}

/** Collector config for the setup page. The key is a placeholder and is never filled in. */
/** One release from a CI step. The key comes from the environment, never from this page. */
export function deploymentSnippet(origin: string): string {
  return [
    `curl -X POST ${origin}/api/deployments/v1/ \\`,
    '  -H "Authorization: Bearer $SENTINEL_INGEST_KEY" \\',
    '  -H "Content-Type: application/json" \\',
    `  -d '{"schema_version":"deployment.v1","events":[{"event_id":"'"$(uuidgen)"'","deployed_at":"'"$(date -u +%Y-%m-%dT%H:%M:%SZ)"'","environment":"production","service":"checkout-api","deployment_id":"v1.4.2"}]}'`,
  ].join("\n");
}

/** How the services reach Sentinel on the Kurulum page. */
export type ConnectionMode = "direct" | "compose" | "collector";
export const DEFAULT_ENVIRONMENT = "production";

/** The only line that may carry a fresh key: an environment variable, never a config body. */
export function keyLine(secret?: string | null, style: "shell" | "dotenv" = "shell"): string {
  const value = secret || copy().keyPlaceholder;
  return style === "shell" ? `export SENTINEL_INGEST_KEY=${value}` : `SENTINEL_INGEST_KEY=${value}`;
}

/** Standard SDK variables: the service sends straight to Sentinel, no extra program. */
export function directSnippet(origin: string, secret?: string | null): string {
  return [
    keyLine(secret),
    "export OTEL_SERVICE_NAME=checkout-api",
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

export function signupMessage(code: string, language: "tr" | "en" = locale.value): string {
  const messages = signupMessages[language];
  return (code !== "fallback" && messages[code]) || messages.fallback!;
}
