import { describe, expect, it } from "vitest";

import { serviceTo, spreadLayout } from "../../src/incidents/spread-layout";

const deps: Array<[string, string]> = [["orders-api", "payments-api"], ["orders-api", "inventory-api"], ["payments-api", "notifications-api"], ["reporting-worker", "orders-api"]];

describe("spread diagram layout", () => {
  it("puts the root first, orders the rest by first flagged minute and draws arrows only for known dependencies", () => {
    const layout = spreadLayout(["payments-api", "orders-api", "inventory-api", "notifications-api"], "orders-api", deps, {
      "orders-api": "2026-12-05T12:00:00Z", "payments-api": "2026-12-05T12:02:00Z",
      "inventory-api": "2026-12-05T12:02:30Z", "notifications-api": "2026-12-05T12:05:00Z",
    });
    expect(layout.nodes.map((node) => [node.service, node.col, node.row, node.root])).toEqual([
      ["orders-api", 0, 0, true], ["inventory-api", 1, 0, false], ["payments-api", 1, 1, false], ["notifications-api", 2, 0, false],
    ]);
    expect(layout.edges).toEqual([
      { from: "orders-api", to: "payments-api" }, { from: "orders-api", to: "inventory-api" }, { from: "payments-api", to: "notifications-api" },
    ]);
    expect(layout.columns).toBe(3);
    expect(layout.rows).toBe(2);
    expect(layout.sentence).toBe("Sapma orders-api servisinde başladı, inventory-api, payments-api ve notifications-api'ye yayıldı.");
  });

  it("keeps the root first even when another service was flagged earlier, and points arrows away from it", () => {
    const layout = spreadLayout(["orders-api", "reporting-worker"], "orders-api", deps, { "reporting-worker": "2026-12-05T11:59:00Z", "orders-api": "2026-12-05T12:00:00Z" });
    expect(layout.edges).toEqual([{ from: "orders-api", to: "reporting-worker" }]);
    expect(serviceTo("reporting-worker")).toBe("reporting-worker'a");
  });
});
