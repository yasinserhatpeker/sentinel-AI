import { describe, expect, it } from "vitest";

import { timelineEntries } from "../../src/incidents/incident-timeline";
import type { IncidentDetail } from "../../src/incidents/types";

function incident(deployments?: IncidentDetail["context"]["deployments"]): IncidentDetail {
  return {
    timeline: [
      { event_type: "opened", occurred_at: "2026-12-05T10:00:00Z", actor: "", decision_id: null, details: {} },
      { event_type: "auto_resolved", occurred_at: "2026-12-05T10:30:00Z", actor: "system", decision_id: null, details: {} },
    ],
    context: { deployments },
  } as unknown as IncidentDetail;
}

describe("timelineEntries", () => {
  it("merges releases into the incident events by time", () => {
    const entries = timelineEntries(incident([
      { evidence_id: "deployment:a", service: "payments-api", relation: "dependency", deployment_id: "v7", deployed_at: "2026-12-05T09:48:00Z", minutes_before_start: 12, commit: null, description: null },
      { evidence_id: "deployment:b", service: "orders-api", relation: "member", deployment_id: "v2", deployed_at: "2026-12-05T10:05:00Z", minutes_before_start: -5, commit: null, description: null },
    ]));
    expect(entries.map((entry) => entry.title)).toEqual([
      "Yeni sürüm yayınlandı · payments-api · v7",
      "Olay açıldı",
      "Yeni sürüm yayınlandı · orders-api · v2",
      "Servis normale döndü, olay kapandı",
    ]);
    expect(entries[0].detail).toBe("bağımlı servis · olaydan 12 dakika önce");
    expect(entries[2].detail).toBe("olay başladıktan 5 dakika sonra");
    expect(entries[3].detail).toBe("Sentinel");
    expect(entries.filter((entry) => entry.release)).toHaveLength(2);
  });

  it("keeps older contexts without releases working", () => {
    expect(timelineEntries(incident()).map((entry) => entry.title)).toEqual(["Olay açıldı", "Servis normale döndü, olay kapandı"]);
  });

  it("names a moved source service in plain words", () => {
    const moved = {
      timeline: [{ event_type: "root_changed", occurred_at: "2026-12-05T10:10:00Z", actor: "system", decision_id: null, details: {} }],
      context: {},
    } as unknown as IncidentDetail;
    expect(timelineEntries(moved).map((entry) => entry.title)).toEqual(["Kaynak servis güncellendi"]);
  });
});
