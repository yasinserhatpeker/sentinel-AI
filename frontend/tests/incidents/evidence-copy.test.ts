import { readFileSync } from "node:fs";
import { afterEach, describe, expect, it } from "vitest";

import { setLocale } from "../../src/i18n";
import { differenceSentence, similarSummary } from "../../src/incidents/evidence-copy";
import type { DifferenceRow, SimilarIncident } from "../../src/incidents/types";

const row = (fields: Partial<DifferenceRow>): DifferenceRow => ({
  dimension: "deployment_id", value: "v2", incident_share: 1, normal_share: 0, incident_count: 33, normal_count: 0, ...fields,
});
const similar = (fields: Partial<SimilarIncident>): SimilarIncident => ({
  id: "i1", root_service: "orders-api", started_at: "2026-12-01T10:00:00Z", resolved_at: null, duration_minutes: 28,
  status: "resolved", severity: "warning", resolved_by: "system", ...fields,
});
const source = (path: string) => readFileSync(new URL(`../../src/${path}`, import.meta.url), "utf8");

afterEach(() => setLocale("tr"));

describe("what is different", () => {
  it("says each row as one plain sentence", () => {
    setLocale("tr");
    expect(differenceSentence(row({}))).toBe("Yavaş ya da hatalı isteklerde v2 sürümünün payı yüzde 100, olaydan önceki tüm isteklerde yüzde 0.");
    expect(differenceSentence(row({ dimension: "event_code", value: "http.client", incident_share: 0.242 })))
      .toContain("giden istek kayıtlarının payı yüzde 24");
    setLocale("en");
    expect(differenceSentence(row({ dimension: "service", value: "payments-api", incident_share: 0.6, normal_share: 0.3 })))
      .toBe("payments-api accounts for 60% of slow or failing requests and 30% of all requests before the incident.");
  });

  it("never uses semicolons or label colons", () => {
    for (const locale of ["tr", "en"] as const) {
      setLocale(locale);
      for (const text of [differenceSentence(row({})), similarSummary(similar({}))]) {
        expect(text).not.toContain(";");
        expect(text).not.toMatch(/^\S+:/);
      }
    }
  });
});

describe("similar past incidents", () => {
  it("say how long they lasted and how they ended", () => {
    setLocale("tr");
    expect(similarSummary(similar({}))).toBe("28 dakika sürdü, kendiliğinden geçti");
    expect(similarSummary(similar({ resolved_by: "person", duration_minutes: 180 }))).toBe("3 saat sürdü, bir kişi kapattı");
    expect(similarSummary(similar({ status: "open" }))).toBe("28 dakika sürdü, hâlâ açık");
    setLocale("en");
    expect(similarSummary(similar({ duration_minutes: 1 }))).toBe("Lasted 1 minute, settled by itself");
  });
});

describe("incident page placement", () => {
  const workspace = source("components/dashboard/IncidentWorkspace.vue");

  it("shows what happened outside the decision record", () => {
    const record = workspace.slice(workspace.indexOf('<details class="incident-record"'), workspace.indexOf("</details>", workspace.indexOf('<details class="incident-record"')));
    expect(record).not.toContain("incident-timeline");
    expect(workspace).toContain('<ol class="incident-timeline">');
  });

  it("puts releases and the comparison beside the chart and similar incidents in the incident block", () => {
    const chart = workspace.indexOf("<IncidentMetricPanel");
    expect(workspace.indexOf("incident-releases")).toBeGreaterThan(chart);
    expect(workspace.indexOf("<IncidentDifference")).toBeGreaterThan(workspace.indexOf("incident-releases"));
    expect(workspace.indexOf("<SimilarIncidents")).toBeGreaterThan(workspace.indexOf('<ol class="incident-timeline">'));
  });

  it("marks releases on the chart with a text alternative", () => {
    const chart = source("components/dashboard/MetricChart.vue");
    expect(chart).toContain("markers?: ChartMarker[]");
    expect(chart).toContain("Grafikte işaretli sürümler");
    expect(source("components/dashboard/IncidentMetricPanel.vue")).toContain(':markers="releaseMarkers"');
  });

  it("loads both blocks with loading, error and empty states", () => {
    for (const file of ["IncidentDifference.vue", "SimilarIncidents.vue"]) {
      const text = source(`components/dashboard/${file}`);
      expect(text, file).toContain("LoadingSkeleton");
      expect(text, file).toContain('role="alert"');
      expect(text, file).toContain("createLatestGate");
    }
    const difference = source("components/dashboard/IncidentDifference.vue");
    for (const state of ["!data.retained", "short_window === 'incident'", "short_window === 'normal'", "!data.rows.length"]) expect(difference).toContain(state);
  });
});
