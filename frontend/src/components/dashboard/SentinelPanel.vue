<script setup lang="ts">
import { defineCopy } from "../../i18n";
import DriftShapes from "./DriftShapes.vue";
import OwlMark from "../shared/OwlMark.vue";

/** Sentinel speaks: serif sentence, plain context and, when there is one, its suggestion. */
defineProps<{ sentence: string; context?: string; suggestion?: string | null; alert?: boolean; actionTo?: string | null; actionLabel?: string }>();

const copy = defineCopy({
  tr: { summary: "Sentinel’in özeti", first: "İlk adım:", review: "Olayı incele" },
  en: { summary: "Sentinel's summary", first: "First step:", review: "Review incident" },
});
</script>

<template>
  <section class="sentinel dash-scene" :aria-label="copy().summary">
    <DriftShapes tone="light" />
    <OwlMark :alert="alert" :size="104" />
    <div class="sentinel-text">
      <p class="dash-say" role="status" aria-live="polite">{{ sentence }}</p>
      <p v-if="context" class="dash-note">{{ context }}</p>
      <p v-if="suggestion" class="sentinel-suggestion"><strong>{{ copy().first }}</strong> {{ suggestion }}</p>
    </div>
    <RouterLink v-if="actionTo" class="dash-btn" :to="actionTo">{{ actionLabel ?? copy().review }} <span class="dash-arrow" aria-hidden="true">→</span></RouterLink>
  </section>
</template>

<style scoped>
.sentinel { display: flex; flex-wrap: wrap; align-items: center; gap: 28px; padding: 28px 32px; border: 1px solid var(--color-line); border-radius: 18px; background: var(--color-card); }
.sentinel-text { display: flex; flex: 1 1 360px; flex-direction: column; gap: 10px; min-width: 0; }
.sentinel-suggestion { margin: 4px 0 0; padding: 12px 14px; border-radius: 10px; background: var(--color-sentinel-surface); color: var(--color-heading); font-size: 15px; line-height: 1.5; }
@media (max-width: 560px) { .sentinel { padding: 20px; gap: 16px; } }
</style>
