import { describe, expect, it } from "vitest";

import { applyFilters, bulkTargets, incidentServices, NO_FILTERS, sameFilter, viewFilter } from "../../src/incidents/list-tools";
import type { IncidentSummary } from "../../src/incidents/types";

// Spec dashboard-ui-refresh, AC11.
const make = (id: string, root: string, services: string[], status: IncidentSummary["status"], severity: IncidentSummary["severity"], owner: number | null = null) =>
  ({ id, root_service: root, services, status, severity, owner: owner ? { id: owner, name: `P${owner}` } : null }) as unknown as IncidentSummary;
const list = [
  make("a", "payments-api", ["payments-api", "checkout"], "open", "critical"),
  make("b", "catalog", ["catalog"], "investigating", "warning", 7),
  make("c", "checkout", ["checkout"], "resolved", "critical"),
];

describe("incident list tools", () => {
  it("lists every service any incident touches, sorted and once", () => {
    expect(incidentServices(list)).toEqual(["catalog", "checkout", "payments-api"]);
  });
  it("filters by a touched service and by severity", () => {
    expect(applyFilters(list, NO_FILTERS).map((item) => item.id)).toEqual(["a", "b", "c"]);
    expect(applyFilters(list, { ...NO_FILTERS, service: "checkout" }).map((item) => item.id)).toEqual(["a", "c"]);
    expect(applyFilters(list, { ...NO_FILTERS, service: "checkout", severity: "critical" }).map((item) => item.id)).toEqual(["a", "c"]);
    expect(applyFilters(list, { ...NO_FILTERS, severity: "warning" }).map((item) => item.id)).toEqual(["b"]);
  });
  it("only moves incidents the change applies to", () => {
    const all = new Set(["a", "b", "c"]);
    expect(bulkTargets(list, all, "investigating").map((item) => item.id)).toEqual(["a"]);
    expect(bulkTargets(list, all, "resolved").map((item) => item.id)).toEqual(["a", "b"]);
    expect(bulkTargets(list, new Set(["c"]), "resolved")).toEqual([]);
  });
  it("filters by owner: mine needs my id, none means nobody took it", () => {
    expect(applyFilters(list, { ...NO_FILTERS, owner: "me" }, 7).map((item) => item.id)).toEqual(["b"]);
    expect(applyFilters(list, { ...NO_FILTERS, owner: "me" }, null)).toEqual([]);
    expect(applyFilters(list, { ...NO_FILTERS, owner: "none" }).map((item) => item.id)).toEqual(["a", "c"]);
  });
  it("stores a view as a versioned filter and compares two of them", () => {
    const stored = viewFilter({ ...NO_FILTERS, service: "catalog" }, "open");
    expect(stored).toEqual({ v: 1, service: "catalog", severity: "all", tab: "open", owner: "any" });
    expect(sameFilter(stored, { ...stored })).toBe(true);
    expect(sameFilter(stored, { ...stored, tab: "all" })).toBe(false);
  });
});
