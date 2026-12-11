import { createPinia, setActivePinia } from "pinia";
import { describe, expect, it } from "vitest";

import { useServiceMapStore } from "../../src/stores/service-map";
import { GLYPHS, rhythmLabels, serviceGlyph, serviceRole } from "../../src/telemetry/service-view";
import type { RhythmBeat } from "../../src/telemetry/series";
import type { OverviewService, SystemOverviewResponse } from "../../src/telemetry/types";

const svc = (service: string, status: OverviewService["status"], extra: Partial<OverviewService> = {}) =>
  ({ service, status, error_rate_percent: 0.2, p95_latency_ms: 120, ...extra }) as OverviewService;
const beats = (values: Array<number | null>): RhythmBeat[] => values.map((value, index) => ({ timestamp: String(index), value, deviating: false, decisionIds: [] }));

describe("service glyphs", () => {
  it("always pairs a glyph with a word and draws silence dashed", () => {
    expect(serviceGlyph("healthy")).toEqual({ kind: "normal", label: "Normal" });
    expect(serviceGlyph("degraded")).toEqual({ kind: "slow", label: "Sapma var" });
    expect(serviceGlyph("unknown")).toEqual({ kind: "silent", label: "Veri gelmiyor" });
    expect(GLYPHS.silent.dashed).toBe(true);
    expect(GLYPHS.normal.dashed).toBe(false);
  });

  it("describes a service only from the project's service map", () => {
    setActivePinia(createPinia());
    useServiceMapStore().descriptions = { "checkout-api": "Takes payments" };
    expect(serviceRole("checkout-api")).toBe("Takes payments");
    expect(serviceRole("unknown-api")).toBeNull();
  });
});

describe("rhythm labels", () => {
  it("is calm for steady traffic and healthy services", () => {
    const overview = { services: [svc("a", "healthy")], slowest_service: { service: "a", p95_latency_ms: 120 }, open_incidents: 0 } as unknown as SystemOverviewResponse;
    expect(rhythmLabels(overview, beats(Array(60).fill(10))).map((item) => item.value)).toEqual(["Her zamanki gibi", "Artış yok", "Normal", "0"]);
  });

  it("names the degraded service for errors and latency", () => {
    const overview = {
      services: [svc("payments-api", "degraded", { error_rate_percent: 4, p95_latency_ms: 2400 }), svc("b", "healthy")],
      slowest_service: { service: "payments-api", p95_latency_ms: 2400 }, open_incidents: 1,
    } as unknown as SystemOverviewResponse;
    const labels = rhythmLabels(overview, beats(Array(60).fill(10)));
    expect(labels[1]).toEqual({ label: "Hatalar", value: "payments-api'de artış", warn: true });
    expect(labels[2]).toEqual({ label: "Yanıt süresi", value: "payments-api'de yavaş", warn: true });
  });

  it("flags traffic drops and silence, and never shows zero while unknown", () => {
    expect(rhythmLabels(null, beats([...Array(45).fill(10), ...Array(15).fill(2)]))[0]!.value).toBe("Her zamankinden az");
    expect(rhythmLabels(null, beats(Array(60).fill(null)))[0]!.value).toBe("Veri gelmiyor");
    expect(rhythmLabels(null, []).map((item) => item.value)).toEqual(["—", "—", "—", "—"]);
  });
});
