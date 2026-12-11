import { describe, expect, it } from "vitest";

import { chartState, finishedBuckets, normalBand } from "../../src/telemetry/chart-state";

const minute = 60_000;
const at = (index: number) => Date.UTC(2026, 11, 4, 11, 0) + index * minute;
const series = (values: number[]) => values.map((value, index) => ({ time: at(index), value }));

describe("service chart state", () => {
  it("keeps flagged minutes out of the normal band", () => {
    const points = series([10, 11, 10, 12, 11, 10, 90]);
    expect(normalBand(points, [at(6)])!.high).toBeLessThan(13);
  });

  it("says since when the latest values are above normal", () => {
    const points = series([10, 11, 10, 12, 11, 40, 42]);
    const state = chartState(points, { low: 10, high: 12 });
    expect(state.warn).toBe(true);
    expect(state.label).toMatch(/^Normalin üstünde, \d\d:\d\d’(den|dan|ten|tan) beri$/);
    expect(chartState(series([10, 11]), { low: 9, high: 12 })).toEqual({ label: "Şu an normal", warn: false });
    expect(chartState([], null)).toEqual({ label: "Veri yok", warn: false });
  });
});

describe("yesterday reference line", () => {
  it("shifts yesterday by a day and leaves missing buckets as gaps", async () => {
    const { DAY_MS, seriesPath, shiftPoints } = await import("../../src/telemetry/chart-state");
    const minute = 60_000;
    const yesterday = [{ time: 0, value: 1 }, { time: minute, value: 2 }, { time: 3 * minute, value: 3 }];
    const shifted = shiftPoints(yesterday, DAY_MS);
    expect(shifted.map((point) => point.time)).toEqual([DAY_MS, DAY_MS + minute, DAY_MS + 3 * minute]);
    expect(seriesPath(shifted, (time) => (time - DAY_MS) / minute, (value) => value, minute * 1.5)).toBe("M0.0 1.0L1.0 2.0M3.0 3.0");
  });
});

describe("finishedBuckets", () => {
  const minute = 60_000;
  const points = [0, 1, 2].map((index) => ({ time: index * minute, value: 30 }));
  it("drops the last bucket while it is still filling", () => {
    expect(finishedBuckets(points, minute, 2 * minute + 20_000)).toHaveLength(2);
  });
  it("keeps it once the bucket has ended", () => {
    expect(finishedBuckets(points, minute, 3 * minute)).toHaveLength(3);
  });
});
