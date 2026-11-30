import { afterEach, describe, expect, it, vi } from "vitest";
import { getTelemetryQuality } from "./service";
import type { TelemetryQualityResponse } from "./types";

const quality: TelemetryQualityResponse = {
  schema_version: "quality.v1",
  environment: "local",
  service: "orders-api",
  checked_at: "2026-11-28T10:00:00Z",
  max_age_minutes: 15,
  status: "complete_feature_lag",
  latest_raw_at: "2026-11-28T09:59:00Z",
  latest_complete_feature_end: "2026-11-28T09:45:00Z",
  expected_windows: 12,
  materialized_windows: 10,
  complete_source_windows: 9,
  missing_windows: 2,
  missing_metric_counts: { "runtime.cpu.usage": 1 },
};

afterEach(() => vi.unstubAllGlobals());

describe("getTelemetryQuality", () => {
  it("sends the selected service and range with local environment and returns quality.v1", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => quality });
    vi.stubGlobal("fetch", fetchMock);

    await expect(getTelemetryQuality("access-token", "orders-api", "all")).resolves.toEqual(quality);
    const [url, options] = fetchMock.mock.calls[0];
    const request = new URL(url, "http://localhost");
    expect(request.pathname).toBe("/api/telemetry/v1/quality/");
    expect(Object.fromEntries(request.searchParams)).toEqual({ environment: "local", service: "orders-api", range: "all" });
    expect(options.headers.Authorization).toBe("Bearer access-token");
  });
});
