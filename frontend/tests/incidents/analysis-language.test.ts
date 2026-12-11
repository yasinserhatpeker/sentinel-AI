import { describe, expect, it } from "vitest";

import { languageRunKey, needsLanguageRun } from "../../src/incidents/analysis-language";
import type { IncidentDetail } from "../../src/incidents/types";

const incident = (overrides: Partial<IncidentDetail>) => ({
  id: "incident-1", analysis: null, analysis_languages: [], context: { evidence_ids: ["decision:1"] }, ...overrides,
}) as unknown as IncidentDetail;

describe("suggestion in the reader's language", () => {
  it("asks once when only the other language has a suggestion", () => {
    const detail = incident({ analysis_languages: ["tr"] });
    expect(needsLanguageRun(detail, "en", new Set())).toBe(true);
    expect(needsLanguageRun(detail, "en", new Set([languageRunKey("incident-1", "en")]))).toBe(false);
  });

  it("leaves the first review to the user", () => {
    expect(needsLanguageRun(incident({}), "en", new Set())).toBe(false);
    expect(needsLanguageRun(incident({ analysis_languages: ["en"] }), "en", new Set())).toBe(false);
  });

  it("does nothing while a suggestion in the reader's language exists or there is no evidence", () => {
    const analysis = { id: "a", status: "pending" } as IncidentDetail["analysis"];
    expect(needsLanguageRun(incident({ analysis, analysis_languages: ["tr"] }), "en", new Set())).toBe(false);
    expect(needsLanguageRun(incident({ analysis_languages: ["tr"], context: { evidence_ids: [] } as unknown as IncidentDetail["context"] }), "en", new Set())).toBe(false);
    expect(needsLanguageRun(null, "en", new Set())).toBe(false);
  });
});
