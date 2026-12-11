import { describe, expect, it } from "vitest";

import { cellLevel, deviationCells, niceMax, overviewMetrics, serviceLines, usualValue } from "../../src/telemetry/overview-chart";
import type { TelemetrySeriesResponse } from "../../src/telemetry/types";

const at = (minute: number) => new Date(Date.UTC(2026, 11, 11, 18, minute)).toISOString();
const response: TelemetrySeriesResponse = {
  schema_version: "telemetry-series.v1", environment: "demo", metric: "http.server.duration",
  start: at(0), end: at(10), bucket: "1m",
  series: [
    { service: "orders-api", unit: "ms", missing_buckets: [], points: [0, 1, 2, 3, 4, 5, 6].map((minute) => ({ timestamp: at(minute), count: 10, average: 0.01, p95: minute === 6 ? 300 : 40 + minute, maximum: null })) },
    { service: "payments-api", unit: "ms", missing_buckets: [], points: [{ timestamp: at(0), count: 4, average: null, p95: null, maximum: null }] },
  ],
  deviations: [{ service: "orders-api", timestamp: at(6), decision_ids: ["d1"] }],
};

describe("overview chart data", () => {
  it("builds one line per service and skips empty values", () => {
    const lines = serviceLines(response, overviewMetrics.latency.pick, ["orders-api", "payments-api", "missing"]);
    expect(lines.map((line) => line.points.length)).toEqual([7, 0, 0]);
    expect(lines[0].deviating).toEqual([Date.parse(at(6))]);
  });

  it("reads the usual value without the deviating minutes", () => {
    const [orders] = serviceLines(response, overviewMetrics.latency.pick, ["orders-api"]);
    expect(usualValue(orders)).toBe(42.5);
    expect(usualValue({ service: "x", points: [{ time: 1, value: 1 }], deviating: [] })).toBeNull();
  });

  it("counts deviating minutes per map cell", () => {
    const [orders, payments] = deviationCells(response, ["orders-api", "payments-api"], 5, 1);
    expect(orders.counts).toEqual([0, 0, 0, 1, 0]);
    expect(payments.counts).toEqual([0, 0, 0, 0, 0]);
    expect(cellLevel(0, 2)).toBe(0);
    expect(cellLevel(2, 2)).toBe(4);
  });

  it("rounds the axis top to a readable number", () => {
    expect(niceMax(342.7)).toBe(350);
    expect(niceMax(0)).toBe(1);
  });
});

describe("overview line smoothing", () => {
  it("drops a one-bucket spike but keeps a lasting rise", async () => {
    const { smoothLine } = await import("../../src/telemetry/overview-chart");
    const spike = [10, 10, 90, 10, 10].map((value, time) => ({ time, value }));
    expect(smoothLine(spike).map((point) => point.value)).toEqual([10, 10, 10, 10, 10]);
    const rise = [10, 10, 90, 90, 90].map((value, time) => ({ time, value }));
    expect(smoothLine(rise).map((point) => point.value)).toEqual([10, 10, 90, 90, 90]);
  });
});

describe("smoothLine edges", () => {
  it("does not let a single spike at the start set the scale", async () => {
    const { smoothLine } = await import("../../src/telemetry/overview-chart");
    const points = [1000, 60, 62, 61].map((value, index) => ({ time: index, value }));
    expect(smoothLine(points)[0]!.value).toBe(60);
  });
});
