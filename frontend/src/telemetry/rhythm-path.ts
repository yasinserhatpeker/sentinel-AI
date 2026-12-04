import type { RhythmBeat } from "./series";

export interface RhythmPaths {
  /** Heartbeat trace for beats with data and no deviation. */
  normal: string;
  /** One path per deviating beat, drawn in the warning colour. */
  deviating: Array<{ path: string; beat: RhythmBeat; x: number }>;
  /** Flat dashed segments where no data arrived. */
  missing: string;
  baseline: number;
}

function median(values: number[]): number {
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[middle]! : ((sorted[middle - 1]! + sorted[middle]!) / 2);
}

const round = (value: number) => Math.round(value * 10) / 10;

/**
 * Draws traffic as an ECG trace: each bucket with data becomes one beat (a small
 * P wave, a QRS spike, a T wave) whose height follows its request count relative to
 * the window's median, so steady traffic reads as a steady pulse.
 */
export function rhythmPaths(beats: RhythmBeat[], width: number, height: number): RhythmPaths {
  const baseline = round(height * 0.62);
  const step = beats.length ? width / beats.length : width;
  const values = beats.flatMap((beat) => (beat.value === null ? [] : [beat.value]));
  const typical = values.length ? Math.max(median(values), 1) : 1;
  const maxRise = height * 0.52;
  let normal = "";
  let missing = "";
  const deviating: RhythmPaths["deviating"] = [];

  beats.forEach((beat, index) => {
    const x0 = index * step;
    if (beat.value === null) {
      missing += `M${round(x0)} ${baseline}H${round(x0 + step)}`;
      return;
    }
    const ratio = Math.min(Math.max(beat.value / typical, 0.25), 1.8);
    const rise = (maxRise / 1.8) * ratio;
    const at = (fraction: number) => round(x0 + step * fraction);
    const segment =
      `M${at(0)} ${baseline}H${at(0.18)}` +
      `Q${at(0.24)} ${round(baseline - rise * 0.14)} ${at(0.3)} ${baseline}` +
      `H${at(0.4)}L${at(0.45)} ${round(baseline + rise * 0.12)}` +
      `L${at(0.5)} ${round(baseline - rise)}L${at(0.56)} ${round(baseline + rise * 0.3)}` +
      `L${at(0.61)} ${baseline}H${at(0.7)}` +
      `Q${at(0.79)} ${round(baseline - rise * 0.22)} ${at(0.88)} ${baseline}H${at(1)}`;
    if (beat.deviating) deviating.push({ path: segment, beat, x: at(0.5) });
    else normal += segment;
  });
  return { normal, deviating, missing, baseline };
}
