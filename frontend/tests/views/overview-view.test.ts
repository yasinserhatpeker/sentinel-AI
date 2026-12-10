import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

// The source folder this test reads from (tests mirror the src/ layout).
const SOURCE_DIR = new URL("../../src/views/", import.meta.url);

const source = (name: string) => readFileSync(fileURLToPath(new URL(name, SOURCE_DIR)), "utf8");

// Guards the "no fabricated zeros while loading" rule. Rhythm labels cover the counters
// themselves (telemetry/service-view.test.ts); views must not fall back to zero.
describe("overview and layout counts", () => {
  it("never fall back to zero for a missing overview", () => {
    expect(source("./OverviewView.vue")).not.toMatch(/\?\? 0\b/);
    expect(source("./DashboardLayout.vue")).not.toMatch(/\?\? 0\b/);
  });

  it("keep the side navigation free of an open-incident count", () => {
    const layout = source("./DashboardLayout.vue");
    expect(layout).not.toContain("dash-nav-count");
    expect(layout).not.toContain(" açık<");
  });
});
