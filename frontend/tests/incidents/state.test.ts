import { describe, expect, it } from "vitest";
import { evidenceLabel, evidenceValue, percentage, reasonLabel, severityLabel } from "../../src/incidents/state";

describe("analysis view state", () => {
  it("formats technical scores without changing their meaning", () => {
    expect(severityLabel("critical")).toBe("Kritik");
    expect(percentage(0.875)).toBe("87.5%");
  });
  it("turns detector evidence into readable Turkish supporting copy", () => {
    expect(evidenceLabel("latency_p95_ms")).toBe("Yanıt süresi (p95)");
    expect(evidenceValue("latency_p95_ms", 123.456)).toBe("123.5 ms");
    expect(evidenceValue("error_rate", 0.125)).toBe("12.50%");
    expect(reasonLabel("median_mad.queue_depth_max.high")).toBe("En uzun kuyruk son dönemdeki değerlerine göre olağandan yüksek.");
  });
});
