import { atClock } from "../telemetry/clock-suffix";
import type { Anomaly, DetectorEvaluation, FaultExperiment, IncidentSummary } from "./types";

export interface FlowStep { title: string; note: string; state: "done" | "current" | "waiting" | "missed"; link?: string }

const clock = (value: string) => new Date(value).toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
const RUNNING = ["pending", "active"];

/**
 * Six steps of a run, derived only from the experiment record and the service's flagged
 * minutes and incidents inside the run's window (see experimentWindow). Analysis is never
 * automatic: step five only says a suggestion can be requested.
 */
const GRACE_MS = 5 * 60_000;

/**
 * The span in which a flagged minute or an incident can belong to this run: from a minute
 * before it started until five minutes after its latest end (expiry, stop or recovery).
 * Five minutes covers the correlation task, which runs every five minutes. A run with no
 * end yet stays open.
 */
export function experimentWindow(experiment: FaultExperiment): { from: number; to: number } {
  const from = Date.parse(experiment.started_at ?? experiment.created_at) - 60_000;
  const ends = [experiment.recovery_until, experiment.stopped_at, experiment.expires_at].filter((value): value is string => Boolean(value)).map(Date.parse);
  return { from, to: ends.length ? Math.max(...ends) + GRACE_MS : Number.POSITIVE_INFINITY };
}

export function experimentSteps(experiment: FaultExperiment, decisions: Anomaly[], incidents: IncidentSummary[], faultName: string): FlowStep[] {
  const span = experimentWindow(experiment);
  const inRun = (value: string) => { const time = Date.parse(value); return time >= span.from && time <= span.to; };
  const decision = [...decisions].filter((item) => item.is_anomaly && inRun(item.window_start)).sort((a, b) => Date.parse(a.window_start) - Date.parse(b.window_start))[0];
  // An incident opened during the run, or else an earlier open one that the run's deviation was added to
  // (correlation joins a new deviation to an incident seen within the last 15 minutes).
  const opened = incidents.filter((item) => inRun(item.started_at)).sort((a, b) => Date.parse(a.started_at) - Date.parse(b.started_at))[0];
  const joined = opened || !decision ? undefined : incidents.filter((item) => Date.parse(item.started_at) < span.from && Date.parse(item.last_seen_at) >= Date.parse(decision.window_start))
    .sort((a, b) => Date.parse(b.started_at) - Date.parse(a.started_at))[0];
  const incident = opened ?? joined;
  const running = RUNNING.includes(experiment.status);
  const ended = !running;
  const failed = experiment.status === "failed";
  const pendingOrMissed: FlowStep["state"] = ended ? "missed" : "waiting";

  const steps: FlowStep[] = [
    { title: "Deney başladı", note: `${experiment.service} üzerinde ${faultName}${experiment.started_at ? `, ${clock(experiment.started_at)}` : ""}`, state: failed ? "missed" : experiment.started_at ? "done" : "current" },
    { title: "Ölçümler toplanıyor", note: "Her dakika yeni ölçüm geliyor", state: experiment.started_at ? "done" : "waiting" },
    { title: "Sentinel sapmayı yakalar", note: decision ? `${clock(decision.window_start)} dakikasında sapma buldu` : ended ? "Bu deneyde sapma bulunmadı" : "Sapma arıyor", state: decision ? "done" : pendingOrMissed },
    { title: "Olay açılır", note: opened ? `Olay ${atClock(clock(opened.started_at))} açıldı` : joined ? `Sapma ${atClock(clock(joined.started_at))} açılan olaya eklendi` : ended ? "Bu deney için olay açılmadı" : "Sapma yakalanırsa Olaylar sayfasına düşer", state: incident ? "done" : pendingOrMissed, link: incident ? `/olaylar/${incident.id}` : undefined },
    { title: "Sentinel inceleyebilir", note: incident ? "Olay sayfasından Sentinel’e inceletebilirsiniz" : "Olay açılınca Sentinel’e inceletebilirsiniz", state: incident ? (incident.analysis_status === "complete" ? "done" : "current") : "waiting", link: incident ? `/olaylar/${incident.id}` : undefined },
    { title: "Deney biter", note: experiment.status === "recovering" ? "Süre doldu, servis toparlanıyor" : ended ? "Servis eski haline döndü" : "Süre dolunca servis kendiliğinden eski haline döner", state: ended && experiment.status !== "recovering" ? "done" : experiment.status === "recovering" ? "current" : "waiting" },
  ];
  // Exactly one step is "current" while the run is live: the first one not yet done.
  if (running) {
    let seen = false;
    for (const step of steps) {
      if (step.state === "current") { if (seen) step.state = "waiting"; seen = true; }
    }
    if (!seen) { const next = steps.find((step) => step.state === "waiting"); if (next) next.state = "current"; }
  }
  return steps;
}

/** One plain outcome for a finished experiment, from the fastest detector's delay. */
export function experimentOutcome(evaluations: DetectorEvaluation[]): string | null {
  if (!evaluations.length) return null;
  const delays = evaluations.map((item) => item.detection_delay_seconds).filter((value): value is number => value !== null);
  if (!delays.length) return "Sentinel fark etmedi";
  const fastest = Math.min(...delays);
  return fastest < 60 ? "Sentinel hemen yakaladı" : `Sentinel ${Math.round(fastest / 60)} dakikada yakaladı`;
}
