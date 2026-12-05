import { describe, expect, it } from "vitest";

import { chartState, normalBand } from "./chart-state";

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
    expect(chartState(series([10, 11]), { low: 9, high: 12 })).toEqual({ label: "Normal", warn: false });
    expect(chartState([], null)).toEqual({ label: "Veri yok", warn: false });
  });
});
