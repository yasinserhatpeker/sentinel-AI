<script setup lang="ts">
import { defineCopy } from "../../i18n";
import { activeEnvironment } from "../../api/workspace-context";
import { computed, onBeforeUnmount, ref, watch } from "vue";

import { detectionNotice, type DetectionNotice } from "../../incidents/detection-notice";
import { getAnomalies, getIncidents } from "../../incidents/service";
import { useOverviewStore } from "../../stores/overview";
import { useSessionStore } from "../../stores/session";
import OwlMark from "../shared/OwlMark.vue";

/**
 * Tells the user, on any dashboard page, when Sentinel catches the running experiment.
 * Polls every 10 s only while an experiment is active or recovering. Each experiment gets
 * one notice. It may be updated in place from "sapma gördü" to the incident link, and a
 * dismissed notice never comes back.
 */
const POLL_MS = 10_000;
const STORAGE_KEY = "sentinel-detection-notices";

const overview = useOverviewStore();
const session = useSessionStore();
const notice = ref<DetectionNotice | null>(null);
let timer: number | undefined;

function readSeen(): Record<string, string> {
  try { return JSON.parse(sessionStorage.getItem(STORAGE_KEY) ?? "{}"); } catch { return {}; }
}
function writeSeen(id: string, state: string) {
  try { sessionStorage.setItem(STORAGE_KEY, JSON.stringify({ ...readSeen(), [id]: state })); } catch { /* private mode: in-memory only */ }
}

const faults = computed(() => [...(overview.data?.active_faults ?? []), ...(overview.data?.recovering_faults ?? [])]);

async function tick() {
  if (document.visibilityState !== "visible") return;
  await overview.load();
  const seen = readSeen();
  for (const fault of faults.value) {
    if (!fault.started_at || seen[fault.id] === "incident" || seen[fault.id] === "dismissed") continue;
    const span = { environment: activeEnvironment(), service: fault.service, start: new Date(Date.parse(fault.started_at) - 60_000).toISOString(), end: new Date().toISOString() };
    const [anomalies, incidents] = await Promise.all([
      session.withFreshAccess((token) => getAnomalies(token, { ...span, limit: "50" })).catch(() => null),
      session.withFreshAccess((token) => getIncidents(token, span)).catch(() => null),
    ]);
    const next = detectionNotice(fault, anomalies?.results ?? [], incidents?.results ?? []);
    if (!next || seen[fault.id] === next.kind) continue;
    writeSeen(fault.id, next.kind);
    notice.value = next;
    return;
  }
}

watch(() => faults.value.length > 0, (running) => {
  window.clearInterval(timer);
  timer = undefined;
  if (running) timer = window.setInterval(() => { void tick(); }, POLL_MS);
}, { immediate: true });
onBeforeUnmount(() => window.clearInterval(timer));

function dismiss() {
  if (notice.value) writeSeen(notice.value.experimentId, notice.value.kind === "incident" ? "incident" : "dismissed");
  notice.value = null;
}

const copy = defineCopy({
  tr: { notice: "Sentinel bildirimi", close: "Bildirimi kapat" },
  en: { notice: "Sentinel notice", close: "Dismiss notice" },
});
</script>

<template>
  <div class="detection-region" role="status" aria-live="polite">
    <Transition name="notice">
      <aside v-if="notice" class="detection-notice" :aria-label="copy().notice">
        <OwlMark :size="36" alert />
        <p>{{ notice.text }}</p>
        <RouterLink class="dash-btn" :to="notice.to" @click="dismiss">{{ notice.linkLabel }} <span class="dash-arrow" aria-hidden="true">→</span></RouterLink>
        <button type="button" class="detection-close" :aria-label="copy().close" @click="dismiss">×</button>
      </aside>
    </Transition>
  </div>
</template>

<style scoped>
.detection-region { position: fixed; right: 24px; bottom: 24px; z-index: 60; }
.detection-notice { display: grid; grid-template-columns: auto minmax(0, 1fr) auto auto; gap: 12px; align-items: center; max-width: min(560px, calc(100vw - 48px)); padding: 14px 14px 14px 16px; border: 1px solid var(--color-line-strong); border-radius: 14px; background: var(--color-card); color: var(--color-ink); box-shadow: 0 14px 34px rgba(16, 33, 53, .18); }
.detection-notice p { margin: 0; font-size: 15px; font-weight: 600; line-height: 1.4; }
.detection-close { display: grid; width: 32px; height: 32px; place-items: center; border: 0; border-radius: 8px; background: transparent; color: var(--color-muted); font-size: 22px; line-height: 1; cursor: pointer; }
@media (hover: hover) { .detection-close:hover { background: var(--color-line); color: var(--color-ink); } }
.notice-enter-active, .notice-leave-active { transition: opacity 200ms ease, transform 200ms ease; }
.notice-enter-from, .notice-leave-to { opacity: 0; transform: translateY(8px); }
@media (max-width: 640px) { .detection-region { right: 12px; bottom: 12px; left: 12px; } .detection-notice { grid-template-columns: auto minmax(0, 1fr) auto; } .detection-notice .dash-btn { grid-column: 2 / 4; justify-self: start; } }
@media (prefers-reduced-motion: reduce) { .notice-enter-active, .notice-leave-active { transition: none; } }
</style>
