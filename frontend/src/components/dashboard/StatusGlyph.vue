<script setup lang="ts">
import { computed } from "vue";

import type { GlyphKind } from "../../telemetry/service-view";
import StatusPill, { type PillTone } from "./StatusPill.vue";

/** Service state as a status pill: green normal, amber slow, grey when no data arrives. */
const props = defineProps<{ kind: GlyphKind; label: string }>();
const tones: Record<GlyphKind, PillTone> = { normal: "green", slow: "amber", silent: "grey" };
const tone = computed(() => tones[props.kind] ?? "grey");
</script>

<template>
  <StatusPill class="status-glyph" :class="`status-glyph--${kind}`" :tone="tone" :label="label" />
</template>
