<script setup lang="ts">
/* Status as a dot and text on a soft tint (spec dashboard-ui-refresh → Status colours).
   green = healthy or resolved, amber = deviation or open, blue = information or in progress,
   violet = Sentinel suggestion, red = critical or error, grey = no data. */
export type PillTone = "green" | "amber" | "blue" | "violet" | "red" | "grey";
withDefaults(defineProps<{ tone?: PillTone; label: string; plain?: boolean }>(), { tone: "grey", plain: false });
</script>

<template>
  <span class="dash-pill" :class="[tone !== 'grey' && `dash-pill--${tone}`, plain && 'dash-pill--plain']">{{ label }}</span>
</template>
