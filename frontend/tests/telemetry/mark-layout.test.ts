import { describe, expect, it } from "vitest";

import { estimateLabelWidth, layoutMarkLabels } from "../../src/telemetry/mark-layout";

const mark = (at: number, time: string) => ({ at, time, item: time });

describe("layoutMarkLabels", () => {
  it("keeps distant marks as separate labels", () => {
    const labels = layoutMarkLabels([mark(0.2, "13:15"), mark(0.6, "13:35")], 1000, "Sentinel fark etti");
    expect(labels.map((label) => label.text)).toEqual(["Sentinel fark etti · 13:15", "Sentinel fark etti · 13:35"]);
  });

  it("joins nearby marks into one range label", () => {
    const labels = layoutMarkLabels([mark(0.6, "13:45"), mark(0.62, "13:50"), mark(0.64, "13:55"), mark(0.66, "14:00")], 1000, "Sentinel fark etti");
    expect(labels).toHaveLength(1);
    expect(labels[0]!.text).toBe("Sentinel fark etti · 13:45–14:00");
    expect(labels[0]!.items).toEqual(["13:45", "13:50", "13:55", "14:00"]);
  });

  it("keeps every label inside the chart and apart from its neighbour", () => {
    const labels = layoutMarkLabels([mark(0.01, "13:00"), mark(0.3, "13:20"), mark(0.995, "14:00")], 700, "Sentinel fark etti");
    for (const label of labels) {
      const half = estimateLabelWidth(label.text) / 2;
      expect(label.left - half).toBeGreaterThanOrEqual(0);
      expect(label.left + half).toBeLessThanOrEqual(700);
    }
    for (let index = 1; index < labels.length; index += 1) {
      const previous = labels[index - 1]!;
      const current = labels[index]!;
      expect(previous.left + estimateLabelWidth(previous.text) / 2).toBeLessThanOrEqual(current.left - estimateLabelWidth(current.text) / 2);
    }
  });

  it("returns nothing before the chart has a width", () => {
    expect(layoutMarkLabels([mark(0.5, "13:00")], 0, "Sentinel fark etti")).toEqual([]);
  });
});
