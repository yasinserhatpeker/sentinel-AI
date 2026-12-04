import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

// Guards the "no fabricated zeros while loading" rule for the overview counters.
describe("SystemOverview counters", () => {
  it("never falls back to zero for a missing overview", () => {
    const source = readFileSync(fileURLToPath(new URL("./SystemOverview.vue", import.meta.url)), "utf8");
    expect(source).not.toMatch(/overview\?\.[a-z_.]+ \?\? 0/);
    expect(source).toContain('value === undefined || value === null ? "—"');
  });
});
