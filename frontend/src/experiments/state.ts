import type { FaultExperiment } from "./types";

export function faultRemainingSeconds(experiment: FaultExperiment, now = Date.now()): number | null {
  const deadline = experiment.status === "recovering" ? experiment.recovery_until : experiment.expires_at;
  if (!deadline || !["active", "recovering"].includes(experiment.status)) return null;
  return Math.max(0, Math.ceil((new Date(deadline).getTime() - now) / 1000));
}

export function activeFaults(experiments: FaultExperiment[], now = Date.now()): FaultExperiment[] {
  return experiments.filter((item) => {
    if (["pending", "active"].includes(item.status)) return true;
    if (item.status !== "recovering") return false;
    return faultRemainingSeconds(item, now) !== 0;
  });
}

export function normalizedFaultDuration(value: unknown): number | null {
  if (value === "" || value === null || value === undefined) return null;
  const duration = Number(value);
  return Number.isInteger(duration) && duration >= 15 && duration <= 600 ? duration : null;
}
