import { sinceClock } from "./clock-suffix";
import { observedRange } from "../analysis/incident-story";

export interface ChartPoint { time: number; value: number }

/**
 * Normal range for a service chart: p10–p90 of the window's values outside the minutes
 * Sentinel flagged, so a deviation does not widen its own "normal".
 */
export function normalBand(points: ChartPoint[], flagged: number[]): { low: number; high: number } | null {
  const skip = new Set(flagged);
  return observedRange(points.filter((point) => !skip.has(point.time)).map((point) => point.value));
}

const clock = (time: number) => new Date(time).toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });

/** Plain state of the latest value against the band, e.g. "Normalin üstünde, 14:20’den beri". */
export function chartState(points: ChartPoint[], band: { low: number; high: number } | null): { label: string; warn: boolean } {
  const last = points.at(-1);
  if (!last) return { label: "Veri yok", warn: false };
  if (!band) return { label: "Aralık için yeterli veri yok", warn: false };
  if (last.value <= band.high) return { label: "Normal", warn: false };
  let since = last.time;
  for (let index = points.length - 1; index >= 0 && points[index]!.value > band.high; index -= 1) since = points[index]!.time;
  return { label: `Normalin üstünde, ${sinceClock(clock(since))} beri`, warn: true };
}
