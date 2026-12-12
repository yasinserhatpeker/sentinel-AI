import { describe, expect, it } from "vitest";

import { incidentReleases, releaseSentence, timelineEntries } from "../../src/incidents/incident-timeline";
import type { IncidentDeployment, IncidentDetail } from "../../src/incidents/types";

const dependencyRelease: IncidentDeployment = { evidence_id: "deployment:a", service: "payments-api", relation: "dependency", deployment_id: "v7", deployed_at: "2026-12-05T09:48:00Z", minutes_before_start: 12, commit: null, description: null };
const memberRelease: IncidentDeployment = { evidence_id: "deployment:b", service: "orders-api", relation: "member", deployment_id: "v2", deployed_at: "2026-12-05T10:05:00Z", minutes_before_start: -5, commit: null, description: null };

function incident(deployments?: IncidentDeployment[], timeline?: IncidentDetail["timeline"]): IncidentDetail {
  return {
    timeline: timeline ?? [
      { event_type: "opened", occurred_at: "2026-12-05T10:00:00Z", actor: "", decision_id: null, details: {} },
      { event_type: "auto_resolved", occurred_at: "2026-12-05T10:30:00Z", actor: "system", decision_id: null, details: {} },
    ],
    anomalies: [{ decision_id: "d1", service: "checkout-api", window_start: "2026-12-05T10:00:00Z", severity: "high", detector_type: "x", correlation_reason: "y" }],
    context: { deployments },
  } as unknown as IncidentDetail;
}

describe("timelineEntries", () => {
  it("merges releases into the incident events by time, as sentences", () => {
    const entries = timelineEntries(incident([memberRelease, dependencyRelease]));
    expect(entries.map((entry) => entry.title)).toEqual([
      "Bağımlı servis payments-api için v7 sürümü yayınlandı",
      "Olay açıldı",
      "orders-api servisine v2 sürümü yayınlandı",
      "Servis normale döndü, olay kendiliğinden kapandı",
    ]);
    expect(entries[0].detail).toBe("olaydan 12 dakika önce");
    expect(entries[2].detail).toBe("olay başladıktan 5 dakika sonra");
    expect(entries[3].detail).toBe("");
    expect(entries.filter((entry) => entry.release)).toHaveLength(2);
  });

  it("keeps older contexts without releases working", () => {
    expect(timelineEntries(incident()).map((entry) => entry.title)).toEqual(["Olay açıldı", "Servis normale döndü, olay kendiliğinden kapandı"]);
  });

  it("names the service, the new status and the moved source service", () => {
    const entries = timelineEntries(incident([], [
      { event_type: "anomaly_linked", occurred_at: "2026-12-05T10:05:00Z", actor: "system", decision_id: "d1", details: {} },
      { event_type: "status_changed", occurred_at: "2026-12-05T10:06:00Z", actor: "u1", decision_id: null, details: { from: "open", to: "investigating" } },
      { event_type: "root_changed", occurred_at: "2026-12-05T10:10:00Z", actor: "system", decision_id: null, details: { to: "orders-api" } },
      { event_type: "root_changed", occurred_at: "2026-12-05T10:11:00Z", actor: "system", decision_id: null, details: {} },
      { event_type: "status_changed", occurred_at: "2026-12-05T10:20:00Z", actor: "u1", decision_id: null, details: { from: "investigating", to: "resolved" } },
    ]));
    expect(entries.map((entry) => entry.title)).toEqual([
      "checkout-api normalin dışına çıktı",
      "Olay incelemeye alındı",
      "Olayın başladığı servis orders-api olarak güncellendi",
      "Olayın başladığı servis güncellendi",
      "Olay kapatıldı",
    ]);
  });
});

describe("releaseSentence", () => {
  it("says who released what and when, member or dependency", () => {
    expect(releaseSentence(dependencyRelease)).toBe("Bağımlı servis payments-api için v7 sürümü yayınlandı, olaydan 12 dakika önce.");
    expect(releaseSentence(memberRelease)).toBe("orders-api servisine v2 sürümü yayınlandı, olay başladıktan 5 dakika sonra.");
    expect(releaseSentence({ ...memberRelease, minutes_before_start: 0 })).toBe("orders-api servisine v2 sürümü yayınlandı, olayla aynı dakikada.");
  });

  it("orders releases oldest first and survives a missing list", () => {
    expect(incidentReleases(incident([memberRelease, dependencyRelease])).map((item) => item.deployment_id)).toEqual(["v7", "v2"]);
    expect(incidentReleases(incident())).toEqual([]);
  });
});
