import { activeEnvironment } from "../api/workspace-context";
import { defineStore } from "pinia";
import { ref, watch } from "vue";

import { locale } from "../i18n";
import { languageRunKey, needsLanguageRun } from "../incidents/analysis-language";
import { analyzeIncident, getIncident, getIncidents, getTrace, setIncidentStatus } from "../incidents/service";
import { setIncidentOwner } from "../people/service";
import type { IncidentDetail, IncidentSummary, TraceDetailResponse } from "../incidents/types";
import { createLatestGate, errorCode } from "./request-state";
import { rangeWindow, useScopeStore } from "./scope";
import { useSessionStore } from "./session";

export const useIncidentsStore = defineStore("incidents", () => {
  const session = useSessionStore();
  const scope = useScopeStore();
  const serviceFilter = ref("*");
  const list = ref<IncidentSummary[]>([]);
  const selected = ref<IncidentDetail | null>(null);
  const loaded = ref(false);
  const loading = ref(false);
  const error = ref("");
  const analysisWaitLong = ref(false);
  const traceDetail = ref<TraceDetailResponse | null>(null);
  const traceLoading = ref(false);
  const traceError = ref("");
  const listGate = createLatestGate();
  const detailGate = createLatestGate();
  const askedLanguageRuns = new Set<string>();

  function listScope() {
    return { environment: activeEnvironment(), ...rangeWindow(scope.analysisRange), service: serviceFilter.value, limit: "100" };
  }

  async function loadList() {
    const ticket = listGate.next();
    loading.value = true;
    error.value = "";
    try {
      const result = (await session.withFreshAccess((token) => getIncidents(token, listScope()))).results;
      if (listGate.isCurrent(ticket)) list.value = result;
    } catch (cause) {
      if (!listGate.isCurrent(ticket)) return;
      list.value = [];
      error.value = errorCode(cause);
    } finally {
      if (listGate.isCurrent(ticket)) {
        loaded.value = true;
        loading.value = false;
      }
    }
  }

  async function open(id: string) {
    const ticket = detailGate.next();
    if (selected.value?.id !== id) {
      traceDetail.value = null;
      traceError.value = "";
    }
    loading.value = true;
    error.value = "";
    try {
      const result = (await session.withFreshAccess((token) => getIncident(token, id, serviceFilter.value))).incident;
      if (detailGate.isCurrent(ticket)) {
        selected.value = result;
        void followLanguage();
      }
    } catch (cause) {
      if (!detailGate.isCurrent(ticket)) return;
      selected.value = null;
      error.value = errorCode(cause);
    } finally {
      if (detailGate.isCurrent(ticket)) loading.value = false;
    }
  }

  /** Background refresh while an AI analysis is pending; keeps the last result on failure. */
  async function poll(id: string) {
    try {
      const detail = await session.withFreshAccess((token) => getIncident(token, id, serviceFilter.value));
      if (selected.value?.id === id) selected.value = detail.incident;
    } catch {
      // A later poll may succeed.
    }
  }

  function clearSelection() {
    detailGate.next();
    selected.value = null;
    traceDetail.value = null;
    traceError.value = "";
    error.value = "";
  }

  async function inspectTrace(traceId: string, observedAt: string) {
    traceLoading.value = true;
    traceError.value = "";
    traceDetail.value = null;
    try {
      traceDetail.value = await session.withFreshAccess((token) => getTrace(token, traceId, observedAt));
    } catch (cause) {
      traceError.value = errorCode(cause);
    } finally {
      traceLoading.value = false;
    }
  }

  /** Sets or clears the selected incident's owner; "me" on an open incident also starts the investigation. */
  async function setOwner(owner: "me" | number | null) {
    if (!selected.value) return;
    const id = selected.value.id;
    loading.value = true;
    error.value = "";
    try {
      selected.value = (await session.withFreshAccess((token) => setIncidentOwner(token, id, owner, locale.value))).incident;
      list.value = (await session.withFreshAccess((token) => getIncidents(token, listScope()))).results;
    } catch (cause) {
      error.value = errorCode(cause);
    } finally {
      loading.value = false;
    }
  }
  /** Moves several incidents one by one; returns how many changed and how many failed. */
  async function changeStatusMany(ids: string[], status: "investigating" | "resolved") {
    loading.value = true;
    let done = 0;
    let failed = 0;
    try {
      for (const id of ids) {
        try {
          const changed = (await session.withFreshAccess((token) => setIncidentStatus(token, id, serviceFilter.value, status))).incident;
          if (selected.value?.id === id) selected.value = changed;
          done += 1;
        } catch {
          failed += 1;
        }
      }
      list.value = (await session.withFreshAccess((token) => getIncidents(token, listScope()))).results;
    } catch (cause) {
      error.value = errorCode(cause);
    } finally {
      loading.value = false;
    }
    return { done, failed };
  }
  async function changeStatus(status: "investigating" | "resolved") {
    if (!selected.value) return;
    const id = selected.value.id;
    loading.value = true;
    error.value = "";
    try {
      selected.value = (await session.withFreshAccess((token) => setIncidentStatus(token, id, serviceFilter.value, status))).incident;
      list.value = (await session.withFreshAccess((token) => getIncidents(token, listScope()))).results;
    } catch (cause) {
      error.value = errorCode(cause);
    } finally {
      loading.value = false;
    }
  }

  async function requestAnalysis() {
    if (!selected.value) return;
    const id = selected.value.id;
    loading.value = true;
    error.value = "";
    try {
      await session.withFreshAccess((token) => analyzeIncident(token, id, serviceFilter.value));
      await open(id);
    } catch (cause) {
      error.value = errorCode(cause);
    } finally {
      loading.value = false;
    }
  }

  /** Sentinel's suggestion is shown only in the reader's language: ask once when only another language has one. */
  async function followLanguage() {
    const language = locale.value;
    if (!needsLanguageRun(selected.value, language, askedLanguageRuns)) return;
    askedLanguageRuns.add(languageRunKey(selected.value!.id, language));
    await requestAnalysis();
  }

  // The detail carries the suggestion in the reader's language, so a language change reloads it.
  watch(locale, () => {
    if (selected.value) void open(selected.value.id);
  });

  return {
    serviceFilter, list, selected, loaded, loading, error, analysisWaitLong, traceDetail, traceLoading, traceError,
    loadList, open, poll, clearSelection, inspectTrace, changeStatus, changeStatusMany, setOwner, requestAnalysis,
  };
});
