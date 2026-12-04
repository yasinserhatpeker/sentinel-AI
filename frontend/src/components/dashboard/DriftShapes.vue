<script setup lang="ts">
/** Landing-style drifting shapes behind a panel; decorative only. */
defineProps<{ tone: "light" | "dark" }>();
</script>

<template>
  <span class="dash-shapes" :class="`dash-shapes--${tone}`" aria-hidden="true"><span /><span /><span /></span>
</template>
