import { describe, expect, it } from "vitest";

import { applyFilters, bulkTargets, incidentServices, NO_FILTERS } from "../../src/incidents/list-tools";
import type { IncidentSummary } from "../../src/incidents/types";

// Spec dashboard-ui-refresh, AC11.
const make = (id: string, root: string, services: string[], status: IncidentSummary["status"], severity: IncidentSummary["severity"]) =>
  ({ id, root_service: root, services, status, severity }) as unknown as IncidentSummary;
const list = [
  make("a", "payments-api", ["payments-api", "checkout"], "open", "critical"),
  make("b", "catalog", ["catalog"], "investigating", "warning"),
  make("c", "checkout", ["checkout"], "resolved", "critical"),
];

describe("incident list tools", () => {
  it("lists every service any incident touches, sorted and once", () => {
    expect(incidentServices(list)).toEqual(["catalog", "checkout", "payments-api"]);
  });
  it("filters by a touched service and by severity", () => {
    expect(applyFilters(list, NO_FILTERS).map((item) => item.id)).toEqual(["a", "b", "c"]);
    expect(applyFilters(list, { service: "checkout", severity: "all" }).map((item) => item.id)).toEqual(["a", "c"]);
    expect(applyFilters(list, { service: "checkout", severity: "critical" }).map((item) => item.id)).toEqual(["a", "c"]);
    expect(applyFilters(list, { service: "*", severity: "warning" }).map((item) => item.id)).toEqual(["b"]);
  });
  it("only moves incidents the change applies to", () => {
    const all = new Set(["a", "b", "c"]);
    expect(bulkTargets(list, all, "investigating").map((item) => item.id)).toEqual(["a"]);
    expect(bulkTargets(list, all, "resolved").map((item) => item.id)).toEqual(["a", "b"]);
    expect(bulkTargets(list, new Set(["c"]), "resolved")).toEqual([]);
  });
});
