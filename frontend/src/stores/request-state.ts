import { TelemetryApiError } from "../telemetry/types";

/** Lifecycle every live view reports; "idle" means nothing has been requested yet. */
export type RequestStatus = "idle" | "loading" | "ready" | "empty" | "partial" | "error";

/**
 * Hands out tickets so only the newest request may write its result. A slower,
 * older response that arrives after a newer one is dropped instead of overwriting it.
 */
export function createLatestGate() {
  let current = 0;
  return {
    next: () => ++current,
    isCurrent: (ticket: number) => ticket === current,
  };
}

export function errorCode(error: unknown): string {
  if (error instanceof TelemetryApiError) return error.status === 404 && error.code === "request_failed" ? "not_found" : error.code;
  return "request_failed";
}
