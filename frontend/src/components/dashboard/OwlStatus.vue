<script setup lang="ts">
import type { OwlStatus } from "../../telemetry/owl-status";
import OwlMark from "./OwlMark.vue";

defineProps<{ status: OwlStatus; updatedAt?: string | null }>();
</script>

<template>
  <section class="owl-status" :class="`owl-status--${status.tone}`" aria-label="Sistem durumu">
    <OwlMark :alert="status.tone === 'alert'" :size="76" />
    <div class="owl-status-text">
      <p class="owl-status-sentence" role="status" aria-live="polite">{{ status.sentence }}</p>
      <p v-if="updatedAt" class="owl-status-meta">Son kontrol {{ new Date(updatedAt).toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' }) }}</p>
    </div>
  </section>
</template>

<style scoped>
.owl-status { display: flex; align-items: center; gap: 20px; padding: 18px 24px; border: 1px solid var(--color-line); border-radius: 18px; background: var(--color-card); box-shadow: 0 8px 18px rgba(16, 33, 53, .06); }
.owl-status--alert { border-color: color-mix(in srgb, var(--color-warn) 55%, var(--color-line)); }
.owl-status-text { min-width: 0; }
.owl-status-sentence { margin: 0; color: var(--color-heading); font-family: var(--font-serif); font-size: clamp(19px, 2vw, 24px); line-height: 1.35; letter-spacing: -.01em; text-wrap: balance; }
.owl-status-meta { margin: 6px 0 0; color: var(--color-muted); font-size: 12px; }
@media (max-width: 560px) { .owl-status { padding: 14px 16px; gap: 14px; } }
</style>
