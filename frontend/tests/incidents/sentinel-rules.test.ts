import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { holdAction } from "../../src/incidents/held-action";
import { detectorsAgree, deviationLevel, evidenceRows, filterIncidents, otherReadings, severityReason, startingTab } from "../../src/incidents/sentinel-finding";
import { leadIncident, overviewSuggestion, serviceSentence } from "../../src/incidents/sentinel-voice";
import type { IncidentDetail, IncidentSummary } from "../../src/incidents/types";

const summary = (id: string, status: IncidentSummary["status"], analysis_status: IncidentSummary["analysis_status"] = null, last = "2026-12-04T10:00:00Z") =>
  ({ id, status, analysis_status, last_seen_at: last, root_service: "payments-api", services: ["payments-api"], severity: "warning" }) as IncidentSummary;

const detail = (id: string, steps: string[], status: "complete" | "pending" = "complete") => ({
  id,
  analysis: { id: "a", status, provider_model: "m", failure_code: null, created_at: "", completed_at: null,
    result: status === "complete" ? { probable_root_cause: "x", confidence: .5, evidence_ids: [], alternative_hypotheses: [], next_steps: steps } : null },
}) as unknown as IncidentDetail;

describe("deviation level", () => {
  it("maps decision severity to three steps", () => {
    expect(deviationLevel(["warning", "critical"])).toEqual({ step: 3, label: "Çok belirgin" });
    expect(deviationLevel(["warning"])).toEqual({ step: 2, label: "Belirgin" });
    expect(deviationLevel(["normal"])).toEqual({ step: 1, label: "Hafif" });
    expect(deviationLevel([])).toEqual({ step: 1, label: "Hafif" });
  });
});

describe("detector agreement", () => {
  const row = (minute: string, detector: string) => ({ decision_id: minute + detector, service: "s", window_start: minute, severity: "warning", detector_type: detector, correlation_reason: "r" }) as IncidentDetail["anomalies"][number];
  it("needs two detectors on the same minute", () => {
    expect(detectorsAgree([row("2026-12-04T10:00:00Z", "isolation_forest"), row("2026-12-04T10:05:00Z", "median_mad")])).toBe(false);
    expect(detectorsAgree([row("2026-12-04T10:00:00Z", "isolation_forest"), row("2026-12-04T10:00:00+00:00", "median_mad")])).toBe(true);
  });
});

describe("overview suggestion", () => {
  it("picks open before investigating and skips resolved", () => {
    expect(leadIncident([summary("r", "resolved"), summary("i", "investigating"), summary("o", "open")])?.id).toBe("o");
    expect(leadIncident([summary("r", "resolved")])).toBeNull();
  });

  it("shows the first next step only for a completed analysis of the lead incident", () => {
    const lead = summary("o", "open", "complete");
    expect(overviewSuggestion(lead, detail("o", ["Önce sağlayıcıya bakın.", "Sonra loglara bakın."]))).toBe("Önce sağlayıcıya bakın.");
    expect(overviewSuggestion(summary("o", "open", "pending"), detail("o", ["x"]))).toBeNull();
    expect(overviewSuggestion(lead, detail("other", ["x"]))).toBeNull();
    expect(overviewSuggestion(lead, detail("o", [], "complete"))).toBeNull();
    expect(overviewSuggestion(lead, detail("o", ["x"], "pending"))).toBeNull();
    expect(overviewSuggestion(null, null)).toBeNull();
  });
});

describe("incident tabs", () => {
  it("filters by status", () => {
    const list = [summary("a", "open"), summary("b", "resolved")];
    expect(filterIncidents(list, "all")).toHaveLength(2);
    expect(filterIncidents(list, "resolved").map((item) => item.id)).toEqual(["b"]);
  });
});

describe("evidence rows", () => {
  const incident = {
    root_service: "reporting-worker", severity: "critical",
    context: { decisions: [
      { service: "reporting-worker", metrics: { request_count: 130, failed_task_count: 120, cpu_average: 12 }, deviations: [
        { metric: "request_count", value: 130, normal: 30, change: 4.3, score: 5 },
        { metric: "failed_task_count", value: 120, normal: 0, change: null, score: 9 },
        { metric: "memory_average_mb", value: 300, normal: null, change: null, score: 2 },
      ] },
      { service: "other-api", metrics: {}, deviations: [{ metric: "latency_p95_ms", value: 900, normal: 100, change: 9, score: 9 }] },
    ] },
  } as unknown as IncidentDetail;

  it("lists only the root's measured deviations, a signal that left zero first", () => {
    const rows = evidenceRows(incident);
    expect(rows.map((row) => row.key)).toEqual(["failed_task_count", "request_count"]);
    expect(rows[0]).toMatchObject({ now: "120", normal: "0", change: "0'dan yükseldi" });
    expect(rows[1]).toMatchObject({ now: "130", normal: "30", change: "4,3 kat" });
  });

  it("keeps readings without a comparison apart", () => {
    const others = otherReadings(incident, evidenceRows(incident).map((row) => row.key));
    expect(others.map((item) => item.key)).toEqual(["cpu_average"]);
  });

  it("explains the severity from the strongest row", () => {
    const rows = evidenceRows(incident);
    expect(severityReason("critical", rows[0]!)).toBe("Başarısız iş 0'dan yükseldiği için kritik düzeyinde.");
    expect(severityReason("warning", rows[1]!)).toBe("İstek sayısı normalin 4,3 katına çıktığı için uyarı düzeyinde.");
    expect(severityReason("critical", null)).toBe("");
  });
});

describe("held status change with browser timers", () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it("calls setTimeout and clearTimeout as plain functions", async () => {
    const realSet = globalThis.setTimeout;
    const realClear = globalThis.clearTimeout;
    // Like a browser: the timer functions refuse another object as `this`.
    const strict = <T extends (...args: never[]) => unknown>(fn: T) => function (this: unknown, ...args: Parameters<T>) {
      if (this !== undefined && this !== globalThis) throw new TypeError("Illegal invocation");
      return fn(...args);
    };
    vi.stubGlobal("setTimeout", strict(realSet as never));
    vi.stubGlobal("clearTimeout", strict(realClear as never));

    const run = vi.fn();
    const held = holdAction(run, 10);
    expect(held.cancel()).toBe(true);
    const sent = vi.fn();
    holdAction(sent, 10);
    await new Promise((resolve) => realSet(resolve, 30));
    expect(run).not.toHaveBeenCalled();
    expect(sent).toHaveBeenCalledTimes(1);
  });
});

describe("held status change", () => {
  beforeEach(() => { vi.useFakeTimers(); });
  afterEach(() => { vi.useRealTimers(); });

  it("sends nothing when undone inside the window", async () => {
    const run = vi.fn();
    const held = holdAction(run, 5000);
    await vi.advanceTimersByTimeAsync(4000);
    expect(held.cancel()).toBe(true);
    await vi.advanceTimersByTimeAsync(5000);
    expect(run).not.toHaveBeenCalled();
  });

  it("sends exactly once after the window or on flush", async () => {
    const run = vi.fn();
    const held = holdAction(run, 5000);
    await vi.advanceTimersByTimeAsync(5000);
    await held.flush();
    expect(run).toHaveBeenCalledTimes(1);
    expect(held.cancel()).toBe(false);

    const early = vi.fn();
    const flushed = holdAction(early, 5000);
    await flushed.flush();
    await vi.advanceTimersByTimeAsync(6000);
    expect(early).toHaveBeenCalledTimes(1);
  });
});

describe("service sentence", () => {
  it("states the status and the flagged minutes without inventing causes", () => {
    expect(serviceSentence({ status: "healthy", flagged: 0, rangeLabel: "Son bir saatte" })).toBe("Şu an normal çalışıyor. Son bir saatte sapma görülmedi.");
    expect(serviceSentence({ status: "degraded", flagged: 3, rangeLabel: "Son 6 saatte" })).toBe("Şu an her zamankinden farklı davranıyor. Son 6 saatte 3 dakika sapma görüldü.");
    expect(serviceSentence({ status: "degraded", flagged: 4, rangeLabel: "Son bir saatte", aboveUsual: [] })).toBe("Sapma işareti sürüyor, ama ölçümler şu an normal aralıkta. Son bir saatte 4 dakika sapma görüldü.");
    expect(serviceSentence({ status: "degraded", flagged: 4, rangeLabel: "Son bir saatte", aboveUsual: ["yanıt süresi"] })).toMatch(/^Şu an her zamankinden farklı davranıyor\./);
    expect(serviceSentence({ status: "unknown", flagged: 0, rangeLabel: "Son 24 saatte" })).toMatch(/^Bu servisten şu an ölçüm gelmiyor\./);
  });

  it("does not call a service calm while one of its charts is above the usual range", () => {
    expect(serviceSentence({ status: "healthy", flagged: 0, rangeLabel: "Son bir saatte", aboveUsual: ["yanıt süresi"] }))
      .toBe("Yanıt süresi şu an normal aralığın üstünde, ama sapma sayacak kadar değil. Son bir saatte sapma görülmedi.");
    expect(serviceSentence({ status: "healthy", flagged: 0, rangeLabel: "Son bir saatte", aboveUsual: ["yanıt süresi", "hatalar", "trafik"] }))
      .toMatch(/^Yanıt süresi, hatalar ve trafik şu an/);
    expect(serviceSentence({ status: "healthy", flagged: 2, rangeLabel: "Son bir saatte", aboveUsual: ["yanıt süresi"] }))
      .toBe("Yanıt süresi şu an normal aralığın üstünde. Son bir saatte 2 dakika sapma görüldü.");
  });
});

describe("incident list age groups", () => {
  it("keeps the last 24 hours on top and moves older incidents to their own group in order", async () => {
    const { splitByAge } = await import("../../src/incidents/sentinel-finding");
    const now = Date.parse("2026-12-05T12:00:00Z");
    const item = (id: string, started_at: string) => ({ id, started_at }) as never;
    const { recent, older } = splitByAge([item("a", "2026-12-05T11:00:00Z"), item("b", "2026-12-04T12:00:00Z"), item("c", "2026-12-03T09:00:00Z"), item("d", "2026-12-04T11:59:00Z")], now);
    expect(recent.map((row: { id: string }) => row.id)).toEqual(["a", "b"]);
    expect(older.map((row: { id: string }) => row.id)).toEqual(["c", "d"]);
  });
});

describe("starting incident tab", () => {
  const item = (id: string, status: "open" | "investigating" | "resolved") => ({ id, status }) as never;
  it("opens on Açık while it has incidents and holds the selection", () => {
    expect(startingTab([item("a", "open"), item("b", "resolved")], null)).toBe("open");
    expect(startingTab([item("a", "open"), item("b", "resolved")], "a")).toBe("open");
  });
  it("opens on Tümü when Açık is empty or the selected incident is elsewhere", () => {
    expect(startingTab([item("b", "resolved")], "b")).toBe("all");
    expect(startingTab([item("b", "resolved")], null)).toBe("all");
    expect(startingTab([item("a", "open"), item("b", "resolved")], "b")).toBe("all");
  });
});
