import { defineCopy } from "../i18n";

/** Pure layout for the incident spread diagram: columns by first flagged minute, arrows along known dependencies. */
export interface SpreadNode { service: string; col: number; row: number; root: boolean }
export interface SpreadEdge { from: string; to: string }
export interface SpreadLayout { nodes: SpreadNode[]; edges: SpreadEdge[]; columns: number; rows: number; sentence: string }

/** Turkish dative for a service name as it is read aloud ("payments-api'ye", "reporting-worker'a"). */
export function serviceTo(name: string): string {
  return /(worker|job|cron|queue|db)$/i.test(name) ? `${name}'a` : `${name}'ye`;
}

const copy = defineCopy({
  tr: {
    started: (root: string, others: string[]) => {
      const list = others.slice(0, -1).concat(serviceTo(others.at(-1) ?? ""));
      const reached = others.length ? `, ${list.length < 2 ? list.join("") : `${list.slice(0, -1).join(", ")} ve ${list.at(-1)}`} yayıldı` : "";
      return `Sapma ${root} servisinde başladı${reached}.`;
    },
  },
  en: {
    started: (root: string, others: string[]) => {
      const list = others.length < 2 ? others.join("") : `${others.slice(0, -1).join(", ")} and ${others.at(-1)}`;
      return others.length ? `The deviation started in ${root} and spread to ${list}.` : `The deviation started in ${root}.`;
    },
  },
});

export function spreadLayout(services: string[], root: string, dependencies: Array<[string, string]>, firstSeen: Record<string, string | undefined>): SpreadLayout {
  const unique = [...new Set([root, ...services])];
  const minute = (service: string) => {
    const value = firstSeen[service];
    return value ? Math.floor(Date.parse(value) / 60_000) : Number.POSITIVE_INFINITY;
  };
  const others = unique.filter((service) => service !== root).sort((a, b) => minute(a) - minute(b) || a.localeCompare(b));
  const columnOf = new Map<string, number>([[root, 0]]);
  let col = 0;
  let previous: number | null = null;
  for (const service of others) {
    const value = minute(service);
    if (previous === null || value !== previous) col += 1;
    previous = value;
    columnOf.set(service, col);
  }
  const rowsUsed = new Map<number, number>();
  const nodes = [root, ...others].map((service) => {
    const column = columnOf.get(service)!;
    const row = rowsUsed.get(column) ?? 0;
    rowsUsed.set(column, row + 1);
    return { service, col: column, row, root: service === root };
  });
  const seen = new Set<string>();
  const edges: SpreadEdge[] = [];
  for (const [a, b] of dependencies) {
    if (!columnOf.has(a) || !columnOf.has(b) || a === b) continue;
    const [from, to] = columnOf.get(a)! <= columnOf.get(b)! ? [a, b] : [b, a];
    if (columnOf.get(from) === columnOf.get(to)) continue;
    const key = `${from}>${to}`;
    if (!seen.has(key)) { seen.add(key); edges.push({ from, to }); }
  }
  return {
    nodes, edges,
    columns: col + 1,
    rows: Math.max(...rowsUsed.values()),
    sentence: copy().started(root, others),
  };
}
