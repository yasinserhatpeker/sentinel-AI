import { describe, expect, it } from "vitest";

import { isSilent, rhythmBeats } from "../../src/telemetry/series";
import type { TelemetrySeriesResponse } from "../../src/telemetry/types";

const response: TelemetrySeriesResponse = {
  schema_version: "telemetry-series.v1",
  environment: "local",
  metric: "http.server.request_count",
  start: "2026-12-04T10:00:00.000Z",
  end: "2026-12-04T10:04:00.000Z",
  bucket: "1m",
  series: [
    { service: "orders-api", unit: "count", points: [{ timestamp: "2026-12-04T10:00:00Z", count: 3, average: 1, p95: 1, maximum: 1 }, { timestamp: "2026-12-04T10:02:00Z", count: 5, average: 1, p95: 1, maximum: 1 }], missing_buckets: [] },
    { service: "payments-api", unit: "count", points: [{ timestamp: "2026-12-04T10:00:00Z", count: 2, average: 1, p95: 1, maximum: 1 }], missing_buckets: [] },
    { service: "reporting-worker", unit: "", points: [], missing_buckets: [] },
  ],
  deviations: [{ service: "orders-api", timestamp: "2026-12-04T10:02:00Z", decision_ids: ["d-1"] }],
};

describe("rhythmBeats", () => {
  it("sums services per bucket and keeps missing buckets null instead of zero", () => {
    const beats = rhythmBeats(response);
    expect(beats.map((beat) => beat.value)).toEqual([5, null, 5, null]);
    expect(beats[2]).toMatchObject({ deviating: true, decisionIds: ["d-1"] });
  });

  it("filters one service and its deviations", () => {
    expect(rhythmBeats(response, "payments-api").map((beat) => [beat.value, beat.deviating])).toEqual([[2, false], [null, false], [null, false], [null, false]]);
  });

  it("marks a service that sent nothing as silent", () => {
    expect(isSilent(rhythmBeats(response, "reporting-worker"))).toBe(true);
    expect(isSilent(rhythmBeats(response, "orders-api"))).toBe(false);
  });
});
