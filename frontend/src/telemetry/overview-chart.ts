/* Data shaping for the Genel durum analysis view (spec dashboard-ui-refresh → option A, requester 2026-12-11):
   one line per service for the chosen measure, a deviation map and each service's usual value. Pure functions. */
import type { SeriesPoint, TelemetrySeriesResponse } from "./types";

export type OverviewMetric = "latency" | "errors" | "traffic";

export interface MetricDef { metric: string; pick: (point: SeriesPoint) => number | null }

export const overviewMetrics: Record<OverviewMetric, MetricDef> = {
  latency: { metric: "http.server.duration", pick: (point) => point.p95 },
  errors: { metric: "http.server.error_rate", pick: (point) => (point.average === null ? null : point.average * 100) },
  traffic: { metric: "http.server.request_count", pick: (point) => point.count },
};

export const isOverviewMetric = (value: unknown): value is OverviewMetric => value === "latency" || value === "errors" || value === "traffic";

export interface LinePoint { time: number; value: number }
export interface ServiceLine { service: string; points: LinePoint[]; deviating: number[] }

/** One line per service in `services` order; points with no value are left out so the line shows a gap. */
export function serviceLines(response: TelemetrySeriesResponse | null, pick: MetricDef["pick"], services: string[]): ServiceLine[] {
  if (!response) return [];
  return services.map((service) => {
    const item = response.series.find((entry) => entry.service === service);
    const points: LinePoint[] = [];
    for (const point of item?.points ?? []) {
      const value = pick(point);
      if (value !== null && Number.isFinite(value)) points.push({ time: Date.parse(point.timestamp), value });
    }
    const deviating = response.deviations.filter((entry) => entry.service === service).map((entry) => Date.parse(entry.timestamp));
    return { service, points, deviating };
  });
}

/** Middle value of a service's non-deviating points: what "usual" means in the table. Null with fewer than five points. */
export function usualValue(line: ServiceLine | undefined): number | null {
  if (!line) return null;
  const flagged = new Set(line.deviating);
  const values = line.points.filter((point) => !flagged.has(point.time)).map((point) => point.value).sort((a, b) => a - b);
  if (values.length < 5) return null;
  const middle = Math.floor(values.length / 2);
  return values.length % 2 ? values[middle] : (values[middle - 1] + values[middle]) / 2;
}

/** Deviating minutes per cell for each service; `cells` equal slices between start and end. */
export function deviationCells(response: TelemetrySeriesResponse | null, services: string[], cells: number, bucketMinutes: number): Array<{ service: string; counts: number[] }> {
  if (!response) return services.map((service) => ({ service, counts: Array(cells).fill(0) }));
  const start = Date.parse(response.start);
  const span = Date.parse(response.end) - start;
  return services.map((service) => {
    const counts = Array<number>(cells).fill(0);
    for (const entry of response.deviations) {
      if (entry.service !== service) continue;
      const index = Math.floor(((Date.parse(entry.timestamp) - start) / span) * cells);
      if (index >= 0 && index < cells) counts[index] += bucketMinutes;
    }
    return { service, counts };
  });
}

/** Colour step 0–4 for a cell: share of the cell's minutes that deviated. */
export function cellLevel(minutes: number, cellMinutes: number): 0 | 1 | 2 | 3 | 4 {
  if (minutes <= 0) return 0;
  const share = minutes / cellMinutes;
  if (share < .25) return 1;
  if (share < .5) return 2;
  if (share < .75) return 3;
  return 4;
}

/** A rounded top for the y axis, so labels read as plain numbers (e.g. 350 rather than 342.7). */
export function niceMax(value: number): number {
  if (value <= 0) return 1;
  const step = 10 ** Math.floor(Math.log10(value));
  for (const factor of [1, 1.5, 2, 2.5, 3, 3.5, 4, 5, 6, 7, 8, 10]) if (factor * step >= value) return factor * step;
  return 10 * step;
}

/** Cell count per range: about 30–48 squares, each a whole number of minutes. */
export const mapCells: Record<"1h" | "6h" | "24h", number> = { "1h": 30, "6h": 36, "24h": 48 };

/** Three-point rolling median: drops one-bucket spikes so the overview reads as trends. The hover keeps raw values. */
export function smoothLine(points: LinePoint[]): LinePoint[] {
  return points.map((point, index) => {
    const window = points.slice(Math.max(0, index - 1), index + 2).map((item) => item.value).sort((a, b) => a - b);
    return { time: point.time, value: window[Math.floor((window.length - 1) / 2)] };
  });
}
