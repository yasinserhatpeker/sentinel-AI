import { defineCopy, intlLocale } from "../i18n";
import type { DifferenceRow, SimilarIncident } from "./types";

// Sentences for "What is different" and "Similar past incidents" (spec incident-page-evidence).
const copy = defineCopy({
  tr: {
    subject: {
      deployment_id: (value: string) => `${value} sürümünün`,
      event_code: (value: string) => `${codeName(value)} kayıtlarının`,
      service: (value: string) => `${value} servisinin`,
    },
    row: (subject: string, now: string, before: string) => `Yavaş ya da hatalı isteklerde ${subject} payı yüzde ${now}, olaydan önceki tüm isteklerde yüzde ${before}.`,
    codes: { "http.server": "gelen istek", "http.client": "giden istek" } as Record<string, string>,
    lasted: (minutes: number) => (minutes >= 120 ? `${Math.round(minutes / 60)} saat sürdü` : `${minutes} dakika sürdü`),
    ended: { system: "kendiliğinden geçti", person: "bir kişi kapattı" } as Record<string, string>,
    open: "hâlâ açık", investigating: "inceleniyor", closed: "kapandı",
  },
  en: {
    subject: {
      deployment_id: (value: string) => `Release ${value} accounts for`,
      event_code: (value: string) => `${codeName(value)} records account for`,
      service: (value: string) => `${value} accounts for`,
    },
    row: (subject: string, now: string, before: string) => `${subject} ${now}% of slow or failing requests and ${before}% of all requests before the incident.`,
    codes: { "http.server": "Incoming request", "http.client": "Outgoing request" },
    lasted: (minutes: number) => (minutes >= 120 ? `Lasted ${Math.round(minutes / 60)} hours` : minutes === 1 ? "Lasted 1 minute" : `Lasted ${minutes} minutes`),
    ended: { system: "settled by itself", person: "closed by a person" },
    open: "still open", investigating: "being investigated", closed: "closed",
  },
});

function codeName(code: string): string {
  return copy().codes[code] ?? code;
}

const percent = (share: number) => Math.round(share * 100).toLocaleString(intlLocale());

/** One plain sentence for a difference row, in the reader's language. */
export function differenceSentence(row: DifferenceRow): string {
  const text = copy();
  return text.row(text.subject[row.dimension](row.value), percent(row.incident_share), percent(row.normal_share));
}

/** "28 dakika sürdü, kendiliğinden geçti" for a similar incident. */
export function similarSummary(item: SimilarIncident): string {
  const text = copy();
  const ending = item.status === "open" ? text.open
    : item.status === "investigating" ? text.investigating
    : (item.resolved_by && text.ended[item.resolved_by]) || text.closed;
  return `${text.lasted(item.duration_minutes)}, ${ending}`;
}
