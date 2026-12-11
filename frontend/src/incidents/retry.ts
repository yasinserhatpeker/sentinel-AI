import type { IncidentDetail } from "./types";

type Analysis = IncidentDetail["analysis"];

/** A pending analysis with a failure code is waiting for a queued retry after a busy provider. */
export const isProviderRetrying = (analysis: Analysis): boolean => analysis?.status === "pending" && !!analysis.failure_code;

/** Poll every 3 s normally and every 10 s while the provider is busy. */
export const analysisPollDelay = (analysis: Analysis): number => (isProviderRetrying(analysis) ? 10_000 : 3_000);

/** The backend retries a busy provider for about four minutes; warn only after that. */
export const ANALYSIS_WAIT_LONG_MS = 5 * 60_000;
