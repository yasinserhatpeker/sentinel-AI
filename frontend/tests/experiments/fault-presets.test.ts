import { describe, expect, it } from "vitest";

import { FAULT_LABELS } from "../../src/experiments/labels";
import { DURATION_OPTIONS, FAULT_OPTIONS, SEVERITY_OPTIONS, allowedServices, availableFaults, presetParameters } from "../../src/experiments/fault-presets";

// As the demo system declares them in its own fault-targets.json.
const common = ["cpu_spike", "database_slowdown", "error_burst", "high_latency", "memory_pressure"];
const targets = [
  { service: "orders-api", fault_types: common },
  { service: "inventory-api", fault_types: [...common, "database_load"] },
  { service: "reporting-worker", fault_types: [...common, "queue_backlog", "task_failure"] },
];

// Mirrors validate_experiment in backend/sentinel/faults/orchestration.py.
const bounds: Record<string, [number, number, boolean]> = {
  delay_ms: [50, 5000, false],
  error_probability: [0.05, 1, false],
  burn_ms: [50, 1000, false],
  query_count: [10, 100, true],
  memory_mb: [8, 64, true],
};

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

  it("offers each fault only on the services the demo system declares for it", () => {
    expect(allowedServices("queue_backlog", targets)).toEqual(["reporting-worker"]);
    expect(allowedServices("database_load", targets)).toEqual(["inventory-api"]);
    expect(allowedServices("high_latency", targets)).toEqual(["orders-api", "inventory-api", "reporting-worker"]);
    expect(availableFaults(targets).map((option) => option.type)).toEqual(FAULT_OPTIONS.map((option) => option.type));
    expect(availableFaults([{ service: "web", fault_types: ["high_latency"] }]).map((option) => option.type)).toEqual(["high_latency"]);
    expect(availableFaults([])).toEqual([]);
  });

  it("keeps durations inside 15–600 seconds", () => {
    for (const { seconds } of DURATION_OPTIONS) expect(seconds >= 15 && seconds <= 600).toBe(true);
  });
});
