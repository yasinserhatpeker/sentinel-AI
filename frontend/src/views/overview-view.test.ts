import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const source = (name: string) => readFileSync(fileURLToPath(new URL(name, import.meta.url)), "utf8");

// Guards the "no fabricated zeros while loading" rule. Rhythm labels cover the counters
// themselves (telemetry/service-view.test.ts); views must not fall back to zero.
describe("overview and layout counts", () => {
  it("never fall back to zero for a missing overview", () => {
    expect(source("./OverviewView.vue")).not.toMatch(/\?\? 0\b/);
    expect(source("./DashboardLayout.vue")).not.toMatch(/\?\? 0\b/);
  });

  it("show the open-incident count only when it is known and above zero", () => {
    expect(source("./DashboardLayout.vue")).toContain('typeof value === "number" && value > 0 ? value : null');
  });
});
