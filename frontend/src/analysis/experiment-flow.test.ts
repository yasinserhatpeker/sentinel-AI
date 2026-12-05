import { describe, expect, it } from "vitest";

import { experimentOutcome, experimentSteps } from "./experiment-flow";
import type { Anomaly, DetectorEvaluation, FaultExperiment, IncidentSummary } from "./types";

const experiment = (status: string) => ({ id: "e", service: "payments-api", fault_type: "high_latency", status, created_at: "2026-12-04T10:00:00Z", started_at: "2026-12-04T10:00:05Z" }) as FaultExperiment;
const decision = { is_anomaly: true, window_start: "2026-12-04T10:05:00Z" } as Anomaly;
const incident = { id: "i", started_at: "2026-12-04T10:05:00Z", analysis_status: null } as IncidentSummary;
const evaluation = (delay: number | null) => ({ detection_delay_seconds: delay }) as DetectorEvaluation;

describe("experiment steps", () => {
  it("has one current step while running and never claims an automatic suggestion", () => {
    const steps = experimentSteps(experiment("active"), [], [], "High latency");
    expect(steps.filter((step) => step.state === "current")).toHaveLength(1);
    expect(steps[2]!.state).toBe("current");
    expect(steps[4]!.title).toBe("Sentinel inceleyebilir");
  });

  it("links the opened incident once detection happened", () => {
    const steps = experimentSteps(experiment("active"), [decision], [incident], "High latency");
    expect(steps[2]!.state).toBe("done");
    expect(steps[3]).toMatchObject({ state: "done", link: "/olaylar/i" });
    expect(steps[4]!.state).toBe("current");
  });

  it("marks missed detection after the run ended", () => {
    const steps = experimentSteps(experiment("completed"), [], [], "High latency");
    expect(steps[2]!.state).toBe("missed");
    expect(steps[5]!.state).toBe("done");
  });
});

describe("experiment outcome", () => {
  it("reports the fastest detector in plain words", () => {
    expect(experimentOutcome([])).toBeNull();
    expect(experimentOutcome([evaluation(null)])).toBe("Sentinel fark etmedi");
    expect(experimentOutcome([evaluation(600), evaluation(0)])).toBe("Sentinel hemen yakaladı");
    expect(experimentOutcome([evaluation(300), evaluation(null)])).toBe("Sentinel 5 dakikada yakaladı");
  });
});
