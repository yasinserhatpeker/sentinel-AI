import type { SeriesBucket, TelemetrySeriesResponse } from "./types";

/** One drawable beat: `value` is null when no data arrived for that bucket. */
export interface RhythmBeat {
  timestamp: string;
  value: number | null;
  deviating: boolean;
  decisionIds: string[];
}

const bucketMs: Record<SeriesBucket, number> = { "1m": 60_000, "5m": 300_000, "15m": 900_000 };

/**
 * Turns a series response into an evenly spaced beat list for one service, or for
 * all services summed (`service` omitted). Missing buckets stay null, never zero.
 */
export function rhythmBeats(response: TelemetrySeriesResponse, service?: string): RhythmBeat[] {
  const step = bucketMs[response.bucket];
  const start = Date.parse(response.start);
  const end = Date.parse(response.end);
  const included = response.series.filter((item) => service === undefined || item.service === service);
  const totals = new Map<number, number>();
  for (const item of included) {
    for (const point of item.points) {
      const key = Date.parse(point.timestamp);
      totals.set(key, (totals.get(key) ?? 0) + point.count);
    }
  }
  const deviations = new Map<number, string[]>();
  for (const deviation of response.deviations) {
    if (service !== undefined && deviation.service !== service) continue;
    const key = Date.parse(deviation.timestamp);
    deviations.set(key, [...(deviations.get(key) ?? []), ...deviation.decision_ids]);
  }
  const beats: RhythmBeat[] = [];
  for (let moment = start; moment < end; moment += step) {
    const decisionIds = deviations.get(moment) ?? [];
    beats.push({ timestamp: new Date(moment).toISOString(), value: totals.get(moment) ?? null, deviating: decisionIds.length > 0, decisionIds });
  }
  return beats;
}

/** True when the service sent nothing at all in the window: draw it grey and dashed. */
export function isSilent(beats: RhythmBeat[]): boolean {
  return beats.every((beat) => beat.value === null);
}
