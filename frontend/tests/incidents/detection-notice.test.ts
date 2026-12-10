import { describe, expect, it } from "vitest";

import { detectionNotice, serviceAt } from "../../src/incidents/detection-notice";

const fault = { id: "exp-1", service: "orders-api", fault_type: "latency", status: "active", started_at: "2026-12-05T12:00:00Z" };
const anomaly = (window_start: string, is_anomaly = true) => ({ service: "orders-api", window_start, is_anomaly }) as never;
const incident = (id: string, started_at: string) => ({ id, started_at, last_seen_at: started_at }) as never;

describe("live detection notice", () => {
  it("stays silent until the service has a flagged minute or an incident after the start", () => {
    expect(detectionNotice(fault, [anomaly("2026-12-05T11:50:00Z"), anomaly("2026-12-05T12:01:00Z", false)], [])).toBeNull();
    expect(detectionNotice({ ...fault, started_at: null }, [anomaly("2026-12-05T12:01:00Z")], [])).toBeNull();
  });

  it("first says it saw a deviation, then points to the incident with the time to detection", () => {
    const seen = detectionNotice(fault, [anomaly("2026-12-05T12:01:00Z")], []);
    expect(seen).toMatchObject({ kind: "deviation", text: "Sentinel orders-api'de sapma gördü", to: "/deneyler" });
    const caught = detectionNotice(fault, [anomaly("2026-12-05T12:01:00Z")], [incident("inc-1", "2026-12-05T12:02:00Z")]);
    expect(caught).toMatchObject({ kind: "incident", text: "Sentinel orders-api'deki sapmayı 2 dakikada yakaladı", to: "/olaylar/inc-1" });
  });

  it("points to an already open incident that the run's deviation joined", () => {
    const open = { id: "old", started_at: "2026-12-05T11:30:00Z", last_seen_at: "2026-12-05T12:02:00Z" } as never;
    expect(detectionNotice(fault, [anomaly("2026-12-05T12:01:00Z")], [open])).toMatchObject({ kind: "incident", to: "/olaylar/old", text: "Sentinel orders-api'deki sapmayı 2 dakikada yakaladı" });
  });

  it("reads service names with the right suffix", () => {
    expect(serviceAt("payments-api")).toBe("payments-api'de");
    expect(serviceAt("reporting-worker", true)).toBe("reporting-worker'daki");
  });
});
