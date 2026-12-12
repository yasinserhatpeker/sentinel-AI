<script setup lang="ts">
/**
 * The SentinelAI mark: three lanes of a time series, the middle one shifted out of line in the
 * brand colour. Read together they draw an S. The outer lanes follow the text colour, so the mark
 * works in light and dark themes. Decorative: the name beside it is the label.
 */
withDefaults(defineProps<{ size?: number }>(), { size: 24 });
</script>

<template>
  <svg class="brand-mark" :width="size" :height="size" viewBox="0 0 32 32" aria-hidden="true" focusable="false">
    <rect x="2" y="4" width="20" height="6.5" rx="3.25" fill="currentColor" />
    <rect x="10" y="12.75" width="20" height="6.5" rx="3.25" fill="var(--color-brand)" />
    <rect x="2" y="21.5" width="20" height="6.5" rx="3.25" fill="currentColor" />
  </svg>
</template>

<style scoped>
.brand-mark { flex: none; }
</style>
