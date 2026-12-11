import { defineCopy, intlLocale } from "../i18n";
import { sinceClock } from "./clock-suffix";
import { observedRange } from "../incidents/incident-story";

export interface ChartPoint { time: number; value: number }

/**
 * Normal range for a service chart: p10–p90 of the window's values outside the minutes
 * Sentinel flagged, so a deviation does not widen its own "normal".
 */
export function normalBand(points: ChartPoint[], flagged: number[]): { low: number; high: number } | null {
  const skip = new Set(flagged);
  return observedRange(points.filter((point) => !skip.has(point.time)).map((point) => point.value));
}

const clock = (time: number) => new Date(time).toLocaleTimeString(intlLocale(), { hour: "2-digit", minute: "2-digit" });

const copy = defineCopy({
  tr: { noData: "Veri yok", fewData: "Aralık için yeterli veri yok", normal: "Şu an normal", above: (since: string) => `Normalin üstünde, ${sinceClock(since)} beri` },
  en: { noData: "No data", fewData: "Not enough data for a range", normal: "Normal now", above: (since: string) => `Above normal since ${since}` },
});

/** Plain state of the latest value against the band, e.g. "Normalin üstünde, 14:20’den beri". */
export function chartState(points: ChartPoint[], band: { low: number; high: number } | null): { label: string; warn: boolean } {
  const last = points.at(-1);
  if (!last) return { label: copy().noData, warn: false };
  if (!band) return { label: copy().fewData, warn: false };
  if (last.value <= band.high) return { label: copy().normal, warn: false };
  let since = last.time;
  for (let index = points.length - 1; index >= 0 && points[index]!.value > band.high; index -= 1) since = points[index]!.time;
  return { label: copy().above(clock(since)), warn: true };
}

/**
 * Drops the last bucket while it is still filling: a count for a minute that has not ended
 * looks like a sudden drop. Only counts need this; averages and percentiles are not partial sums.
 */
export function finishedBuckets(points: ChartPoint[], bucketMs: number, now = Date.now()): ChartPoint[] {
  const last = points.at(-1);
  return last && last.time + bucketMs > now ? points.slice(0, -1) : points;
}

export const DAY_MS = 86_400_000;

/** Moves a series by `ms` so yesterday's values line up under today's. */
export function shiftPoints(points: ChartPoint[], ms: number): ChartPoint[] {
  return points.map((point) => ({ time: point.time + ms, value: point.value }));
}

/** SVG path that breaks wherever two neighbouring points are further apart than `maxStepMs` (missing buckets stay gaps). */
export function seriesPath(points: ChartPoint[], toX: (time: number) => number, toY: (value: number) => number, maxStepMs: number): string {
  let path = "";
  let previous: ChartPoint | null = null;
  for (const point of points) {
    path += `${previous && point.time - previous.time <= maxStepMs ? "L" : "M"}${toX(point.time).toFixed(1)} ${toY(point.value).toFixed(1)}`;
    previous = point;
  }
  return path;
}
