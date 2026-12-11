import { describe, expect, it } from "vitest";

import { incidentSuggestion } from "../../src/incidents/suggestion";
import type { IncidentDetail, SuggestionResult } from "../../src/incidents/types";

const builtIn: SuggestionResult = {
  probable_root_cause: "inventory-api servisinde veri tabanı sorgu süresi arttı.", confidence: 0.8, evidence_ids: ["decision:1"],
  alternative_hypotheses: [], next_steps: ["inventory-api servisinin yavaş sorgularını kontrol edin."], root_service: "inventory-api",
};
const external: SuggestionResult = { ...builtIn, probable_root_cause: "Dış öneri", next_steps: ["Dış adım"] };

function incident(extra: Partial<IncidentDetail>): IncidentDetail {
  return { id: "i1", finding: builtIn, analysis_enabled: false, analysis: null, ...extra } as unknown as IncidentDetail;
}

describe("incidentSuggestion", () => {
  it("shows the built-in finding and no ask action while external suggestions are off", () => {
    const shown = incidentSuggestion(incident({
      analysis: { id: "a1", status: "complete", result: external, provider_model: null, failure_code: null, created_at: "", completed_at: "" },
    }));
    expect(shown.result).toBe(builtIn);
    expect(shown.canAsk).toBe(false);
    expect(shown.key).toBe("finding-i1");
  });

  it("uses a complete external suggestion only when switched on", () => {
    const analysis = { id: "a1", status: "complete" as const, result: external, provider_model: null, failure_code: null, created_at: "", completed_at: "", outdated: true };
    const shown = incidentSuggestion(incident({ analysis_enabled: true, analysis }));
    expect(shown).toMatchObject({ result: external, key: "a1", outdated: true, canAsk: true });
  });

  it("keeps the built-in finding visible when an external attempt fails", () => {
    const analysis = { id: "a1", status: "failed" as const, result: null, provider_model: null, failure_code: "analysis_provider_unavailable", created_at: "", completed_at: "" };
    expect(incidentSuggestion(incident({ analysis_enabled: true, analysis }))).toMatchObject({ result: builtIn, failed: true, canAsk: true });
  });

  it("works for older responses without a finding", () => {
    expect(incidentSuggestion(incident({ finding: undefined })).result).toBeNull();
  });
});
