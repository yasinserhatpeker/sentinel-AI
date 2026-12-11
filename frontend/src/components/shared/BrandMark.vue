<script setup lang="ts">
/** The SentinelAI mark: a plain square with a signal line. Decorative; the name sits next to it. */
withDefaults(defineProps<{ size?: number }>(), { size: 28 });
</script>

<template>
  <svg class="brand-mark" :width="size" :height="size" viewBox="0 0 64 64" aria-hidden="true">
    <rect width="64" height="64" rx="14" fill="#193353" />
    <path d="M11 34h10l5-12 8 22 6-15 3 5h10" fill="none" stroke="#eaf1f8" stroke-linecap="round" stroke-linejoin="round" stroke-width="4.5" />
  </svg>
</template>

<style scoped>
.brand-mark { flex: none; }
</style>
