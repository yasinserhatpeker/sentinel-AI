<script setup lang="ts">
import { defineCopy } from "../../i18n";
import { incidentShortTitle, statusLabel } from "../../incidents/sentinel-finding";
import type { IncidentSummary } from "../../incidents/types";
import { incidentStatusTone } from "../../incidents/status-tone";
import StatusPill from "./StatusPill.vue";

defineProps<{ incident: IncidentSummary; selected: boolean; when: string; delay: number; checkable?: boolean; checked?: boolean }>();
const copy = defineCopy({ tr: { ready: "Öneri hazır", pick: (title: string) => `${title} seç` }, en: { ready: "Suggestion ready", pick: (title: string) => `Select ${title}` } });
defineEmits<{ inspect: [id: string]; toggle: [id: string] }>();
</script>

<template>
  <div class="incident-row-wrap" :class="{ 'is-checkable': checkable, 'is-selected': selected }">
  <input v-if="checkable" type="checkbox" class="incident-check" :checked="checked" :aria-label="copy().pick(incidentShortTitle(incident))" @change="$emit('toggle', incident.id)" />
  <button type="button" class="incident-row" :data-incident="incident.id" :class="{ 'is-selected': selected }" :aria-current="selected ? 'true' : undefined" @click="$emit('inspect', incident.id)">
    <span class="incident-row-meta"><StatusPill :tone="incidentStatusTone(incident.status)" :label="statusLabel(incident.status)" /><span>{{ when }}</span><span v-if="incident.owner" class="incident-row-owner">{{ incident.owner.name }}</span></span>
    <strong>{{ incidentShortTitle(incident) }}</strong>
    <StatusPill v-if="incident.analysis_status === 'complete'" class="incident-row-flag" tone="violet" :label="copy().ready" plain />
  </button>
  </div>
</template>

<style scoped>
.incident-row { position: relative; display: grid; justify-items: start; gap: 6px; width: 100%; padding: 12px 16px; border: 0; border-radius: 0; background: transparent; color: var(--color-ink); font: inherit; text-align: left; cursor: pointer; }
.incident-row-wrap { position: relative; }
.incident-row-wrap + .incident-row-wrap { border-top: 1px solid var(--color-line); }
.incident-row-wrap.is-checkable .incident-row { padding-left: 44px; }
.incident-check { position: absolute; z-index: 1; top: 14px; left: 16px; width: 16px; height: 16px; margin: 0; accent-color: var(--tint-blue-mark); cursor: pointer; }
@media (hover: hover) { .incident-row:hover { background: var(--color-surface); } }
.incident-row.is-selected, .incident-row.is-selected:hover { background: var(--tint-blue-bg); }
.incident-row.is-selected::before { content: ""; position: absolute; top: 0; bottom: 0; left: 0; width: 2px; background: var(--tint-blue-mark); }
.incident-row-owner::before { content: "·"; margin-right: 8px; }
.incident-row strong { color: var(--color-heading); font-size: var(--text-base); font-weight: 600; }
.incident-row-meta { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 8px; color: var(--color-muted); font-size: var(--text-sm); }
</style>
