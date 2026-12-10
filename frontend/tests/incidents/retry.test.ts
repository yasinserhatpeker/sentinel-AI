import { describe, expect, it } from "vitest";
import { analysisPollDelay, isProviderRetrying } from "../../src/incidents/retry";

const analysis = (status: "pending" | "complete" | "failed", failure_code: string | null) => ({
  id: "a", status, provider_model: null, result: null, failure_code, created_at: "", completed_at: null,
});

describe("provider retry state", () => {
  it("treats a pending analysis with a failure code as a queued retry", () => {
    expect(isProviderRetrying(analysis("pending", "analysis_provider_unavailable"))).toBe(true);
    expect(isProviderRetrying(analysis("pending", null))).toBe(false);
    expect(isProviderRetrying(analysis("failed", "analysis_provider_unavailable"))).toBe(false);
    expect(isProviderRetrying(null)).toBe(false);
  });

  it("polls slower while the provider is busy", () => {
    expect(analysisPollDelay(analysis("pending", null))).toBe(3_000);
    expect(analysisPollDelay(analysis("pending", "analysis_provider_rate_limited"))).toBe(10_000);
  });
});
