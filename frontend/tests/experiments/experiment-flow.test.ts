import { describe, expect, it } from "vitest";

import { experimentOutcome, experimentSteps } from "../../src/experiments/experiment-flow";
import type { Anomaly, IncidentSummary } from "../../src/incidents/types";
import type { DetectorEvaluation, FaultExperiment } from "../../src/experiments/types";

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

  it("ignores incidents and flagged minutes from long after the run ended", () => {
    const finished = { ...experiment("completed"), expires_at: "2026-12-04T10:05:05Z", recovery_until: "2026-12-04T10:06:05Z" } as FaultExperiment;
    const later = { ...incident, id: "late", started_at: "2026-12-04T13:45:00Z" } as IncidentSummary;
    const lateDecision = { is_anomaly: true, window_start: "2026-12-04T13:45:00Z" } as Anomaly;
    const steps = experimentSteps(finished, [lateDecision], [later], "High latency");
    expect(steps[2]!.state).toBe("missed");
    expect(steps[3]).toMatchObject({ state: "missed", link: undefined });
    const inGrace = { ...incident, id: "grace", started_at: "2026-12-04T10:10:00Z" } as IncidentSummary;
    expect(experimentSteps(finished, [], [inGrace, later], "High latency")[3]).toMatchObject({ state: "done", link: "/olaylar/grace" });
    // An incident opened before the run that kept receiving deviations through it is where the run's deviation went.
    const earlier = { ...incident, id: "open", started_at: "2026-12-04T09:30:00Z", last_seen_at: "2026-12-04T13:15:00Z" } as IncidentSummary;
    const caught = { is_anomaly: true, window_start: "2026-12-04T10:02:00Z" } as Anomaly;
    expect(experimentSteps(finished, [caught], [earlier, later], "High latency")[3]).toMatchObject({ state: "done", link: "/olaylar/open" });
    expect(experimentSteps(finished, [caught], [earlier], "High latency")[3]!.note).toMatch(/açılan olaya eklendi$/);
    // Without a deviation in the run there is nothing to join.
    expect(experimentSteps(finished, [], [earlier], "High latency")[3]!.state).toBe("missed");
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
