import { describe, expect, it } from "vitest";

import { owlStatus } from "../../src/telemetry/owl-status";
import type { OverviewService, SystemOverviewResponse } from "../../src/telemetry/types";

const service = (name: string, status: OverviewService["status"]) => ({ service: name, status }) as OverviewService;
const overview = (services: OverviewService[], open_incidents = 0) => ({ services, open_incidents }) as SystemOverviewResponse;

describe("owlStatus", () => {
  it("never claims health while loading or after a failed request", () => {
    expect(owlStatus({ overview: null, loading: true, error: "" })).toEqual({ tone: "unknown", sentence: "Servisleri kontrol ediyorum…" });
    expect(owlStatus({ overview: overview([service("a", "healthy")]), loading: false, error: "request_failed" }).tone).toBe("unknown");
  });

  it("says all is well only when every service is healthy", () => {
    expect(owlStatus({ overview: overview([service("a", "healthy"), service("b", "healthy")]), loading: false, error: "" }))
      .toEqual({ tone: "calm", sentence: "Her şey yolunda: 2 servisin hepsi normal ritminde çalışıyor." });
  });

  it("puts open incidents before degraded services", () => {
    const result = owlStatus({ overview: overview([service("orders-api", "degraded"), service("b", "healthy")], 2), loading: false, error: "" });
    expect(result).toEqual({ tone: "alert", sentence: "2 açık olay incelemenizi bekliyor ve orders-api servisinde sapma sürüyor." });
  });

  it("names degraded services without incidents", () => {
    expect(owlStatus({ overview: overview([service("a", "degraded"), service("b", "degraded"), service("c", "healthy")]), loading: false, error: "" }).sentence)
      .toBe("a ve b servislerinde olağan dışı bir değişim var. Diğer servisler normal ritminde.");
  });

  it("distinguishes all-silent from partly silent systems", () => {
    expect(owlStatus({ overview: overview([service("a", "unknown")]), loading: false, error: "" }).sentence).toContain("hiçbir servisten");
    expect(owlStatus({ overview: overview([service("a", "unknown"), service("b", "healthy")]), loading: false, error: "" }))
      .toEqual({ tone: "quiet", sentence: "Servisler normal görünüyor, ancak a servisinden ölçüm gelmiyor." });
  });
});
