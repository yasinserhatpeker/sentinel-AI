<script setup lang="ts">
/** The SentinelAI owl from the landing walkthrough, as a standalone mark. */
withDefaults(defineProps<{ alert?: boolean; size?: number }>(), { alert: false, size: 64 });
</script>

<template>
  <svg class="owl-mark" :class="{ 'owl-mark--alert': alert }" :width="size" :height="size" viewBox="356 140 146 196" aria-hidden="true">
    <g class="owl-mark-body">
      <path class="owl-mark-wings" d="M385 222q-17-14-22 6 6 19 22 28M469 222q17-14 22 6-6 19-22 28" fill="var(--color-owl-ink)" stroke="var(--color-owl-ink)" stroke-width="2.5" />
      <ellipse cx="427" cy="263" rx="48" ry="57" fill="var(--color-owl-body)" stroke="var(--color-owl-ink)" stroke-width="3" />
      <path d="M391 216 389 169l27 18M463 216l2-47-27 18" fill="var(--color-owl-body)" stroke="var(--color-owl-ink)" stroke-width="3" stroke-linejoin="round" />
      <circle cx="427" cy="211" r="45" fill="var(--color-owl-body)" stroke="var(--color-owl-ink)" stroke-width="3" />
      <g class="owl-mark-eyes">
        <ellipse cx="408" cy="213" rx="22" ry="25" fill="var(--color-owl-eye)" /><ellipse cx="447" cy="213" rx="22" ry="25" fill="var(--color-owl-eye)" />
        <circle cx="410" cy="212" r="13" fill="#ffffff" /><circle cx="445" cy="212" r="13" fill="#ffffff" />
        <circle class="owl-mark-pupil" cx="413" cy="212" r="6" fill="var(--color-owl-ink)" /><circle class="owl-mark-pupil" cx="448" cy="212" r="6" fill="var(--color-owl-ink)" />
      </g>
      <path d="m425 229 10 0-5 12Z" fill="var(--color-owl-beak)" stroke="var(--color-owl-eye)" stroke-width="1.5" />
      <path d="M408 315v13m39-13v13" stroke="var(--color-owl-feet)" stroke-width="8" stroke-linecap="round" />
      <path class="owl-mark-scan" d="M383 150q44-37 90 0" fill="none" stroke="var(--color-warn)" stroke-width="4" stroke-linecap="round" />
    </g>
  </svg>
</template>

<style scoped>
.owl-mark { flex: none; overflow: visible; }
.owl-mark-body { transform-origin: 427px 250px; animation: owl-breathe 3.2s ease-in-out infinite; }
.owl-mark-eyes { transform-box: fill-box; transform-origin: center; animation: owl-blink 5.5s infinite; }
.owl-mark-scan { opacity: 0; transition: opacity .3s ease; }
.owl-mark-pupil { transition: transform .4s ease; }
.owl-mark--alert .owl-mark-body { rotate: -5deg; }
.owl-mark--alert .owl-mark-scan { opacity: 1; animation: owl-scan 1.2s ease-in-out infinite; }
.owl-mark--alert .owl-mark-pupil { transform: translateX(-4px); }
@keyframes owl-breathe { 50% { translate: 0 -4px; } }
@keyframes owl-scan { 50% { opacity: .35; } }
@keyframes owl-blink { 0%, 93%, 100% { transform: scaleY(1); } 96% { transform: scaleY(.12); } }
@media (prefers-reduced-motion: reduce) { .owl-mark-body, .owl-mark-scan, .owl-mark-eyes { animation: none; } }
</style>
