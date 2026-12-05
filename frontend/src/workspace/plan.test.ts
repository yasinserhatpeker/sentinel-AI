import { describe, expect, it } from "vitest";

import { atLimit, collectorSnippet, projectMessage, signupMessage, usageLabel, usageShare } from "./plan";

describe("workspace plan helpers", () => {
  it("reads usage against the plan limit", () => {
    expect(usageLabel({ service_count: 2, service_limit: 3 })).toBe("2 / 3 servis");
    expect(usageLabel({ service_count: 5, service_limit: null })).toBe("5 servis");
    expect(usageShare({ service_count: 2, service_limit: 4 })).toBe(0.5);
    expect(usageShare({ service_count: 5, service_limit: null })).toBeNull();
    expect(atLimit({ service_count: 3, service_limit: 3 })).toBe(true);
    expect(atLimit({ service_count: 9, service_limit: null })).toBe(false);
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
  it("explains the free project limit and falls back for unknown codes", () => {
    expect(projectMessage("free_project_limit")).toContain("bir proje");
    expect(projectMessage("anything")).toContain("yeniden deneyin");
  });
});
