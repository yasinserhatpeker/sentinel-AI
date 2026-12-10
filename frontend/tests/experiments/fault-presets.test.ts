import { describe, expect, it } from "vitest";

import { FAULT_LABELS } from "../../src/experiments/labels";
import { DURATION_OPTIONS, FAULT_OPTIONS, SEVERITY_OPTIONS, allowedServices, presetParameters } from "../../src/experiments/fault-presets";

// Mirrors validate_experiment in backend/sentinel/faults/orchestration.py.
const bounds: Record<string, [number, number, boolean]> = {
  delay_ms: [50, 5000, false],
  error_probability: [0.05, 1, false],
  burn_ms: [50, 1000, false],
  query_count: [10, 100, true],
  memory_mb: [8, 64, true],
};
const services = ["orders-api", "payments-api", "inventory-api", "notifications-api", "reporting-worker"];

describe("fault presets", () => {
  it("covers all eight faults with English names", () => {
    expect(FAULT_OPTIONS.map((option) => option.type).sort()).toEqual(Object.keys(FAULT_LABELS).sort());
    expect(Object.values(FAULT_LABELS)).toContain("Error burst");
  });

  it("produces exactly one in-bounds parameter for every fault and severity", () => {
    for (const option of FAULT_OPTIONS) {
      for (const { value } of SEVERITY_OPTIONS) {
        const parameters = presetParameters(option.type, value);
        expect(Object.keys(parameters)).toEqual([option.parameter]);
        const [low, high, integer] = bounds[option.parameter]!;
        const chosen = parameters[option.parameter]!;
        expect(chosen).toBeGreaterThanOrEqual(low);
        expect(chosen).toBeLessThanOrEqual(high);
        if (integer) expect(Number.isInteger(chosen)).toBe(true);
      }
    }
  });

  it("orders severities from light to strong", () => {
    for (const option of FAULT_OPTIONS) {
      const [light, medium, strong] = SEVERITY_OPTIONS.map(({ value }) => presetParameters(option.type, value)[option.parameter]!);
      expect(light).toBeLessThan(medium!);
      expect(medium).toBeLessThan(strong!);
    }
  });

  it("limits restricted faults to the services the server accepts", () => {
    expect(allowedServices("queue_backlog", services)).toEqual(["reporting-worker"]);
    expect(allowedServices("task_failure", services)).toEqual(["reporting-worker"]);
    expect(allowedServices("database_load", services)).toEqual(["inventory-api"]);
    expect(allowedServices("high_latency", services)).toEqual(services);
  });

  it("keeps durations inside 15–600 seconds", () => {
    for (const { seconds } of DURATION_OPTIONS) expect(seconds >= 15 && seconds <= 600).toBe(true);
  });
});
