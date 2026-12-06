<script setup lang="ts">
import { incidentShortTitle, statusLabel } from "../../analysis/sentinel-finding";
import type { IncidentSummary } from "../../analysis/types";
import OwlMark from "../shared/OwlMark.vue";

defineProps<{ incident: IncidentSummary; selected: boolean; when: string; delay: number }>();
defineEmits<{ inspect: [id: string] }>();
</script>

<template>
  <button type="button" class="incident-row dash-rise" :style="{ '--rise-delay': `${delay}ms` }" :class="{ 'is-selected': selected }" :aria-current="selected ? 'true' : undefined" @click="$emit('inspect', incident.id)">
    <span class="incident-row-meta"><span :class="`is-${incident.status}`">{{ statusLabel(incident.status) }}</span> · {{ when }}</span>
    <strong>{{ incidentShortTitle(incident) }}</strong>
    <span v-if="incident.analysis_status === 'complete'" class="incident-row-flag"><OwlMark :size="16" /> Sentinel inceledi</span>
  </button>
</template>

<style scoped>
.incident-row { display: grid; gap: 6px; width: 100%; padding: 14px 16px; border: 1px solid var(--color-line); border-radius: 12px; background: var(--color-card); color: var(--color-ink); text-align: left; cursor: pointer; transition: border-color 170ms ease, transform 190ms ease, box-shadow 190ms ease, background-color 170ms ease; }
@media (hover: hover) { .incident-row:hover { border-color: var(--color-line-strong); transform: translateX(3px); box-shadow: 0 5px 14px rgba(20, 55, 95, .08); } }
.incident-row.is-selected { border-color: var(--color-heading); box-shadow: inset 3px 0 0 var(--color-heading); }
.incident-row strong { font-size: 15px; font-weight: 650; }
.incident-row-flag { display: inline-flex; align-items: center; gap: 6px; color: var(--color-heading); font-size: 13px; font-weight: 600; }
.incident-row-meta { color: var(--color-muted); font-size: 13px; }
.is-open { color: var(--color-warn-ink); font-weight: 700; }
.is-investigating { color: var(--color-primary); font-weight: 700; }
</style>
