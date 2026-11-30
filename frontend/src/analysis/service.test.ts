import { afterEach, describe, expect, it, vi } from "vitest";
import { getIncidents, getIncident, setIncidentStatus } from "./service";

afterEach(() => vi.unstubAllGlobals());

describe("incident service scope", () => {
  it("sends an explicit all-service scope for list, detail and status", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ results: [], incident: {} }) });
    vi.stubGlobal("fetch", fetchMock);
    const scope = { environment: "local" as const, service: "*", start: "2026-11-28T09:00:00Z", end: "2026-11-28T10:00:00Z" };

    await getIncidents("token", scope);
    await getIncident("token", "incident-id", "*");
    await setIncidentStatus("token", "incident-id", "*", "investigating");

    expect(new URL(fetchMock.mock.calls[0][0], "http://localhost").searchParams.get("service")).toBe("*");
    expect(new URL(fetchMock.mock.calls[1][0], "http://localhost").searchParams.get("service")).toBe("*");
    expect(JSON.parse(fetchMock.mock.calls[2][1].body).service).toBe("*");
  });
});
