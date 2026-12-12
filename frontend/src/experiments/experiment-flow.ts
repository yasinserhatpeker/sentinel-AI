import { defineCopy, intlLocale } from "../i18n";
import { atClock } from "../telemetry/clock-suffix";
import type { Anomaly, IncidentSummary } from "../incidents/types";
import type { DetectorEvaluation, FaultExperiment } from "./types";

export interface FlowStep { title: string; note: string; state: "done" | "current" | "waiting" | "missed"; link?: string }

const clock = (value: string) => new Date(value).toLocaleTimeString(intlLocale(), { hour: "2-digit", minute: "2-digit" });
const RUNNING = ["pending", "active"];

const copy = defineCopy({
  tr: {
    started: "Deney başladı",
    startedNote: (service: string, fault: string, at: string | null) => `${service} üzerinde ${fault.toLocaleLowerCase("tr")}${at ? `, ${at}` : ""}`,
    collecting: "Ölçümler toplanıyor",
    collectingNote: "Her dakika yeni ölçüm geliyor",
    catches: "Sentinel sapmayı yakalar",
    found: (at: string) => `Sapma ${atClock(at)} yakalandı`,
    notFound: "Bu deneyde sapma bulunmadı",
    searching: "Sapma arıyor",
    opens: "Olay açılır",
    opened: (at: string) => `Olay ${atClock(at)} açıldı`,
    joined: (at: string) => `Sapma ${atClock(at)} açılan olaya eklendi`,
    noIncident: "Bu deney için olay açılmadı",
    willOpen: "Sapma yakalanırsa Olaylar sayfasına düşer",
    review: "Sentinel inceleyebilir",
    reviewReady: "Olay sayfasından Sentinel’e inceletebilirsiniz",
    reviewLater: "Olay açılınca Sentinel’e inceletebilirsiniz",
    ends: "Deney biter",
    recovering: "Süre doldu, servis toparlanıyor",
    restored: "Servis eski haline döndü",
    willRestore: "Süre dolunca servis kendiliğinden eski haline döner",
    missed: "Sentinel fark etmedi",
    instant: "Sentinel hemen yakaladı",
    inMinutes: (minutes: number) => `Sentinel ${minutes} dakikada yakaladı`,
  },
  en: {
    started: "Experiment started",
    startedNote: (service: string, fault: string, at: string | null) => `${fault} on ${service}${at ? `, ${at}` : ""}`,
    collecting: "Collecting measurements",
    collectingNote: "New measurements arrive every minute",
    catches: "Sentinel catches the deviation",
    found: (at: string) => `Deviation caught at ${at}`,
    notFound: "No deviation found in this experiment",
    searching: "Looking for a deviation",
    opens: "Incident opens",
    opened: (at: string) => `Incident opened at ${at}`,
    joined: (at: string) => `Deviation added to the incident opened at ${at}`,
    noIncident: "No incident was opened for this experiment",
    willOpen: "If a deviation is caught, it shows up on the Incidents page",
    review: "Sentinel can review it",
    reviewReady: "Ask Sentinel to review it from the incident page",
    reviewLater: "Ask Sentinel to review it once the incident opens",
    ends: "Experiment ends",
    recovering: "Time is up, the service is recovering",
    restored: "The service is back to normal",
    willRestore: "The service goes back to normal on its own when time is up",
    missed: "Sentinel didn't notice it",
    instant: "Sentinel caught it right away",
    inMinutes: (minutes: number) => (minutes === 1 ? "Sentinel caught it in 1 minute" : `Sentinel caught it in ${minutes} minutes`),
  },
});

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

  const t = copy();
  const steps: FlowStep[] = [
    { title: t.started, note: t.startedNote(experiment.service, faultName, experiment.started_at ? clock(experiment.started_at) : null), state: failed ? "missed" : experiment.started_at ? "done" : "current" },
    { title: t.collecting, note: t.collectingNote, state: experiment.started_at ? "done" : "waiting" },
    { title: t.catches, note: decision ? t.found(clock(decision.window_start)) : ended ? t.notFound : t.searching, state: decision ? "done" : pendingOrMissed },
    { title: t.opens, note: opened ? t.opened(clock(opened.started_at)) : joined ? t.joined(clock(joined.started_at)) : ended ? t.noIncident : t.willOpen, state: incident ? "done" : pendingOrMissed, link: incident ? `/olaylar/${incident.id}` : undefined },
    { title: t.review, note: incident ? t.reviewReady : t.reviewLater, state: incident ? (incident.analysis_status === "complete" ? "done" : "current") : "waiting", link: incident ? `/olaylar/${incident.id}` : undefined },
    { title: t.ends, note: experiment.status === "recovering" ? t.recovering : ended ? t.restored : t.willRestore, state: ended && experiment.status !== "recovering" ? "done" : experiment.status === "recovering" ? "current" : "waiting" },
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
  if (!delays.length) return copy().missed;
  const fastest = Math.min(...delays);
  return fastest < 60 ? copy().instant : copy().inMinutes(Math.round(fastest / 60));
}
