import { describe, expect, it } from "vitest";

import { atProjectLimit, collectorSnippet, composeConfigSnippet, composeServiceSnippet, directSnippet, keyLine, projectLimitOffer, projectMessage, projectUsageLabel, signupMessage, UPGRADE_PATH, usageLabel } from "../../src/workspace/plan";

describe("workspace plan helpers", () => {
  it("counts services without a limit", () => {
    expect(usageLabel({ service_count: 0 })).toBe("0 servis");
    expect(usageLabel({ service_count: 42 })).toBe("42 servis");
  });

  it("never puts a key into the collector snippet", () => {
    const snippet = collectorSnippet("https://sentinel.example");
    expect(snippet).toContain("endpoint: https://sentinel.example/api/otlp");
    expect(snippet).toContain("${env:SENTINEL_INGEST_KEY}");
    expect(snippet).not.toMatch(/snt_[a-z0-9]/);
  });

  it("connects services directly with standard variables and the key only on its own line", () => {
    const secret = "snt_abc123_secretvalue";
    const placeholder = directSnippet("https://sentinel.example");
    expect(placeholder).toContain("export OTEL_EXPORTER_OTLP_ENDPOINT=https://sentinel.example/api/otlp");
    expect(placeholder).toContain("OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf");
    expect(placeholder).toContain("deployment.environment.name=production");
    expect(placeholder).toContain("export SENTINEL_INGEST_KEY=ANAHTARINIZ");
    expect(placeholder).not.toMatch(/snt_[a-z0-9]/);
    const filled = directSnippet("https://sentinel.example", secret).split("\n");
    expect(filled.filter((line) => line.includes(secret))).toEqual([`export SENTINEL_INGEST_KEY=${secret}`]);
    expect(filled.find((line) => line.includes("OTEL_EXPORTER_OTLP_HEADERS"))).toContain("${SENTINEL_INGEST_KEY}");
  });

  it("keeps the key out of every Collector config and in a dotenv line only", () => {
    const configs = [composeServiceSnippet(), composeConfigSnippet("https://sentinel.example"), collectorSnippet("https://sentinel.example")];
    for (const config of configs) expect(config).not.toMatch(/snt_|ANAHTARINIZ/);
    expect(composeServiceSnippet()).toContain("env_file: .env");
    const compose = composeConfigSnippet("https://sentinel.example");
    expect(compose).toContain("endpoint: https://sentinel.example/api/otlp");
    expect(compose).toContain("receivers: [otlp]");
    expect(compose).toContain("action: insert");
    expect(keyLine("snt_x_y", "dotenv")).toBe("SENTINEL_INGEST_KEY=snt_x_y");
    expect(keyLine(null, "dotenv")).toBe("SENTINEL_INGEST_KEY=ANAHTARINIZ");
  });

  it("explains signup errors in plain words", () => {
    expect(signupMessage("signup_email_taken")).toContain("zaten bir hesap");
    expect(signupMessage("unknown")).toContain("oluşturulamadı");
    expect(signupMessage("signup_email_taken", "en")).toBe("An account with this email already exists. Try signing in.");
    expect(signupMessage("unknown", "en")).toContain("couldn't create");
  });
});

describe("projectMessage", () => {
  it("explains the project limit and falls back for unknown codes", () => {
    expect(projectMessage("project_limit_reached")).toContain("proje sınırına");
    expect(projectMessage("anything")).toContain("yeniden deneyin");
  });
});

describe("project limits", () => {
  it("counts projects against the account plan", () => {
    expect(projectUsageLabel({ project_count: 1, project_limit: 1 })).toBe("1 / 1 proje");
    expect(projectUsageLabel({ project_count: 7, project_limit: null })).toBe("7 proje");
    expect(atProjectLimit({ project_count: 1, project_limit: 1 })).toBe(true);
    expect(atProjectLimit({ project_count: 4, project_limit: 5 })).toBe(false);
    expect(atProjectLimit({ project_count: 40, project_limit: null })).toBe(false);
    expect(atProjectLimit(null)).toBe(false);
  });

  it("offers Premium to free accounts and the team to premium accounts", () => {
    expect(projectLimitOffer("free")).toEqual({ message: expect.stringContaining("Premium'a yükseltin"), action: "Premium'a yükseltin", to: UPGRADE_PATH });
    expect(UPGRADE_PATH).toBe("/contact?interest=monitoring");
    expect(projectLimitOffer("premium").message).toContain("beş proje");
    expect(projectLimitOffer("premium").to).toBe("/contact");
  });
});
