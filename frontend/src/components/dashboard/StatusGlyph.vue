<script setup lang="ts">
import { computed } from "vue";

import { GLYPHS, type GlyphKind } from "../../telemetry/service-view";

/** Rhythm glyph plus word: blue beat normal, orange beat slow, grey dashed line silent. */
const props = defineProps<{ kind: GlyphKind; label: string }>();
const glyph = computed(() => GLYPHS[props.kind]);
</script>

<template>
  <span class="status-glyph" :class="`status-glyph--${kind}`">
    <svg width="18" height="12" viewBox="0 0 18 12" aria-hidden="true"><path :d="glyph.path" fill="none" stroke="currentColor" stroke-width="1.6" :stroke-dasharray="glyph.dashed ? '3 3' : undefined" stroke-linejoin="round" stroke-linecap="round" /></svg>
    <span>{{ label }}</span>
  </span>
</template>

<style scoped>
.status-glyph { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; font-weight: 600; white-space: nowrap; color: var(--color-muted); }
.status-glyph svg { flex: none; }
.status-glyph--normal svg { color: var(--color-primary); }
.status-glyph--slow { color: var(--color-warn-ink); }
.status-glyph--slow svg { color: var(--color-warn-icon); }
.status-glyph--silent svg { color: var(--color-silent); }
</style>
