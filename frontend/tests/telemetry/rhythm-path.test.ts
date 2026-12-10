import { describe, expect, it } from "vitest";

import { rhythmPaths } from "../../src/telemetry/rhythm-path";
import type { RhythmBeat } from "../../src/telemetry/series";

const beat = (value: number | null, deviating = false): RhythmBeat => ({ timestamp: "2026-12-04T10:00:00Z", value, deviating, decisionIds: deviating ? ["d"] : [] });

describe("rhythmPaths", () => {
  it("draws data as beats, gaps as flat missing segments and deviations separately", () => {
    const paths = rhythmPaths([beat(10), beat(null), beat(30, true)], 300, 100);
    expect(paths.normal.startsWith("M0 62H")).toBe(true);
    expect(paths.missing).toBe("M100 62H200");
    expect(paths.deviating).toHaveLength(1);
    expect(paths.deviating[0]!.x).toBe(250);
  });

  it("keeps steady traffic at an even height", () => {
    const paths = rhythmPaths([beat(20), beat(20), beat(20)], 300, 100);
    const peaks = paths.normal.split("M").filter(Boolean).map((segment) => Math.min(...[...segment.matchAll(/[LQ][\d.]+ ([\d.]+)/g)].map((match) => Number(match[1]))));
    expect(peaks).toHaveLength(3);
    expect(new Set(peaks).size).toBe(1);
  });

  it("returns empty paths for a silent window", () => {
    const paths = rhythmPaths([beat(null), beat(null)], 200, 100);
    expect(paths.normal).toBe("");
    expect(paths.deviating).toEqual([]);
    expect(paths.missing).toBe("M0 62H100M100 62H200");
  });
});
