<script setup lang="ts">
import { incidentShortTitle, statusLabel } from "../../incidents/sentinel-finding";
import type { IncidentSummary } from "../../incidents/types";

defineProps<{ incident: IncidentSummary; selected: boolean; when: string; delay: number }>();
defineEmits<{ inspect: [id: string] }>();
</script>

<template>
  <button type="button" class="incident-row dash-rise" :style="{ '--rise-delay': `${delay}ms` }" :class="{ 'is-selected': selected }" :aria-current="selected ? 'true' : undefined" @click="$emit('inspect', incident.id)">
    <span class="incident-row-meta"><span :class="`is-${incident.status}`">{{ statusLabel(incident.status) }}</span> · {{ when }}</span>
    <strong>{{ incidentShortTitle(incident) }}</strong>
    <span v-if="incident.analysis_status === 'complete'" class="incident-row-flag"><span class="incident-row-dot" aria-hidden="true"></span>Sentinel inceledi</span>
  </button>
</template>

<style scoped>
.incident-row { display: grid; gap: 5px; width: 100%; padding: 14px 18px; border: 0; border-radius: 0; background: transparent; color: var(--color-ink); text-align: left; cursor: pointer; transition: background-color 170ms ease; }
.incident-row + .incident-row { border-top: 1px solid var(--color-line); }
@media (hover: hover) { .incident-row:hover { background: var(--color-surface); } }
.incident-row.is-selected, .incident-row.is-selected:hover { background: var(--color-surface-alt); }
.incident-row.is-selected strong { color: var(--color-heading); }
.incident-row strong { font-size: 15px; font-weight: 650; }
.incident-row-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--color-ok); }
.incident-row-flag { display: inline-flex; align-items: center; gap: 6px; color: var(--color-heading); font-size: 13px; font-weight: 600; }
.incident-row-meta { display: inline-flex; align-items: center; gap: 4px; color: var(--color-muted); font-size: 13px; }
.incident-row-meta > span::before { content: ""; display: inline-block; width: 7px; height: 7px; margin-right: 7px; border-radius: 50%; background: var(--color-silent); vertical-align: 1px; }
.incident-row-meta > .is-open::before { background: var(--color-warn); }
.incident-row-meta > .is-investigating::before { background: var(--color-primary); }
.incident-row-meta > .is-resolved::before { background: var(--color-ok); }
.is-open { color: var(--color-warn-ink); font-weight: 700; }
.is-investigating { color: var(--color-primary); font-weight: 700; }
</style>
