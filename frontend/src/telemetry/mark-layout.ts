// Places text labels over chart marks without overlap: nearby marks share one label
// that shows their time range, and every label stays inside the chart width.

export interface MarkInput<T> {
  /** Horizontal position as a fraction of the chart width, 0–1. */
  at: number;
  time: string;
  item: T;
}

export interface MarkLabel<T> {
  /** Label centre in pixels, already kept inside the chart. */
  left: number;
  text: string;
  items: T[];
}

const CHARACTER_WIDTH = 7;
const LABEL_PADDING = 8;
const LABEL_GAP = 14;

export const labelText = (prefix: string, first: string, last: string) =>
  first === last ? `${prefix} · ${first}` : `${prefix} · ${first}–${last}`;

export const estimateLabelWidth = (text: string) => text.length * CHARACTER_WIDTH + LABEL_PADDING;

export function layoutMarkLabels<T>(marks: MarkInput<T>[], widthPx: number, prefix: string): MarkLabel<T>[] {
  if (!marks.length || widthPx <= 0) return [];
  const sorted = [...marks].sort((left, right) => left.at - right.at);
  const groups: MarkInput<T>[][] = [];
  for (const mark of sorted) {
    const group = groups[groups.length - 1];
    if (group) {
      const first = group[0]!;
      const merged = labelText(prefix, first.time, mark.time);
      const centre = ((first.at + mark.at) / 2) * widthPx;
      const previousText = labelText(prefix, first.time, group[group.length - 1]!.time);
      const previousRight = ((first.at + group[group.length - 1]!.at) / 2) * widthPx + estimateLabelWidth(previousText) / 2;
      // Join while the next mark's own label would start before this label ends.
      if (mark.at * widthPx - estimateLabelWidth(labelText(prefix, mark.time, mark.time)) / 2 < previousRight + LABEL_GAP
        || centre - estimateLabelWidth(merged) / 2 < 0) {
        group.push(mark);
        continue;
      }
    }
    groups.push([mark]);
  }
  const labels = groups.map((group) => {
    const first = group[0]!;
    const last = group[group.length - 1]!;
    const text = labelText(prefix, first.time, last.time);
    const half = estimateLabelWidth(text) / 2;
    const centre = ((first.at + last.at) / 2) * widthPx;
    return { left: Math.min(Math.max(centre, half), Math.max(half, widthPx - half)), text, items: group.map((mark) => mark.item), half };
  });
  // Clamping at the edges can push two labels together again; shift right-to-left.
  for (let index = labels.length - 2; index >= 0; index -= 1) {
    const current = labels[index]!;
    const next = labels[index + 1]!;
    const limit = next.left - next.half - LABEL_GAP - current.half;
    if (current.left > limit) current.left = Math.max(current.half, limit);
  }
  return labels.map(({ left, text, items }) => ({ left, text, items }));
}
