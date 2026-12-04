<script setup lang="ts">
import { computed } from "vue";

const props = defineProps<{ status: "healthy" | "degraded" | "unknown" }>();
// Shape and words carry the state too; colour is never the only signal.
const view = computed(() => ({
  healthy: { label: "Normal", icon: "M4 8.5 7 11.5 12 5" },
  degraded: { label: "Sapma var", icon: "M8 4v5M8 11.5v.5" },
  unknown: { label: "Veri gelmiyor", icon: "M4 8h8" },
}[props.status]));
</script>

<template>
  <span class="status-badge" :class="`status-badge--${status}`">
    <svg viewBox="0 0 16 16" aria-hidden="true"><path :d="view.icon" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" /></svg>
    {{ view.label }}
  </span>
</template>

<style scoped>
.status-badge { display: inline-flex; align-items: center; gap: 5px; min-height: 26px; padding: 0 10px 0 7px; border: 1px solid currentColor; border-radius: 999px; font-size: 12px; font-weight: 700; white-space: nowrap; }
.status-badge svg { width: 14px; height: 14px; }
.status-badge--healthy { color: var(--color-ok); }
.status-badge--degraded { color: var(--color-bad); }
.status-badge--unknown { color: var(--color-stale); border-style: dashed; }
</style>
