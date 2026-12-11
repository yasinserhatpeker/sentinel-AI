<script setup lang="ts">
import { defineCopy } from "../../i18n";
import { incidentShortTitle, statusLabel } from "../../incidents/sentinel-finding";
import type { IncidentSummary } from "../../incidents/types";
import { incidentStatusTone } from "../../incidents/status-tone";
import StatusPill from "./StatusPill.vue";

defineProps<{ incident: IncidentSummary; selected: boolean; when: string; delay: number }>();
const copy = defineCopy({ tr: { ready: "Öneri hazır" }, en: { ready: "Suggestion ready" } });
defineEmits<{ inspect: [id: string] }>();
</script>

<template>
  <button type="button" class="incident-row" :class="{ 'is-selected': selected }" :aria-current="selected ? 'true' : undefined" @click="$emit('inspect', incident.id)">
    <span class="incident-row-meta"><StatusPill :tone="incidentStatusTone(incident.status)" :label="statusLabel(incident.status)" /><span>{{ when }}</span></span>
    <strong>{{ incidentShortTitle(incident) }}</strong>
    <StatusPill v-if="incident.analysis_status === 'complete'" class="incident-row-flag" tone="violet" :label="copy().ready" plain />
  </button>
</template>

<style scoped>
.incident-row { position: relative; display: grid; justify-items: start; gap: 6px; width: 100%; padding: 12px 16px; border: 0; border-radius: 0; background: transparent; color: var(--color-ink); font: inherit; text-align: left; cursor: pointer; }
.incident-row + .incident-row { border-top: 1px solid var(--color-line); }
@media (hover: hover) { .incident-row:hover { background: var(--color-surface); } }
.incident-row.is-selected, .incident-row.is-selected:hover { background: var(--tint-blue-bg); }
.incident-row.is-selected::before { content: ""; position: absolute; top: 0; bottom: 0; left: 0; width: 2px; background: var(--tint-blue-mark); }
.incident-row strong { color: var(--color-heading); font-size: var(--text-base); font-weight: 600; }
.incident-row-meta { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 8px; color: var(--color-muted); font-size: var(--text-sm); }
</style>
