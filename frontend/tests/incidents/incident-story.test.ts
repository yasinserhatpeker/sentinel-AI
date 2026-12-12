import { describe, expect, it } from "vitest";

import { incidentStory, observedRange } from "../../src/incidents/incident-story";
import type { IncidentDetail } from "../../src/incidents/types";

const incident = (overrides: Partial<IncidentDetail> = {}) => ({
  id: "i", environment: "local", root_service: "payments-api", services: ["payments-api", "inventory-api"],
  status: "open", severity: "critical", started_at: "2026-12-04T10:00:00Z", last_seen_at: "2026-12-04T10:12:00Z",
  resolved_at: null, correlation_version: "incident-correlation.v1", anomaly_count: 4, ...overrides,
}) as IncidentDetail;

describe("incidentStory", () => {
  it("tells where it started, how long, the spread and the status", () => {
    const story = incidentStory(incident());
    expect(story[0]).toMatch(/^payments-api servisinde saat .* civarında kritik bir sapma başladı\.$/);
    expect(story[1]).toBe("12 dakika içinde 4 olağan dışı ölçüm bu olayda toplandı.");
    expect(story[2]).toBe("Sapma bağlı servise de yansıdı (inventory-api).");
    expect(story[3]).toBe("Olay açık ve henüz kimse incelemeye almadı.");
  });

  it("says when nothing spread", () => {
    expect(incidentStory(incident({ services: ["payments-api"], status: "resolved" })).slice(2)).toEqual([
      "Başka bir servise yayıldığına dair işaret yok.",
      "Olay çözüldü olarak kapatıldı.",
    ]);
  });
});

describe("observedRange", () => {
  it("returns the 10th–90th percentile band", () => {
    expect(observedRange([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11])).toEqual({ low: 2, high: 10 });
  });

  it("refuses to invent a band from too little data", () => {
    expect(observedRange([1, 2, 3])).toBeNull();
  });
});
