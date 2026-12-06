import type { Locale } from "../i18n";
import type { IncidentDetail } from "./types";

/** One automatic run per incident and language, so a failed run is never repeated on its own. */
export const languageRunKey = (id: string, language: Locale) => `${id}:${language}`;

/**
 * True when Sentinel already reviewed this incident in another language but not in the
 * reader's, so the page should ask once for the reader's language. An incident that was
 * never reviewed waits for the user to ask.
 */
export function needsLanguageRun(detail: IncidentDetail | null, language: Locale, asked: ReadonlySet<string>): boolean {
  if (!detail || detail.analysis || !detail.context.evidence_ids.length) return false;
  if (!(detail.analysis_languages ?? []).some((item) => item !== language)) return false;
  return !asked.has(languageRunKey(detail.id, language));
}
