import { describe, expect, it } from "vitest";

import { atProjectLimit, collectorSnippet, projectLimitOffer, projectMessage, projectUsageLabel, signupMessage, UPGRADE_PATH, usageLabel } from "./plan";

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

  it("explains signup errors in plain words", () => {
    expect(signupMessage("signup_email_taken")).toContain("zaten bir hesap");
    expect(signupMessage("unknown")).toContain("oluşturulamadı");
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
