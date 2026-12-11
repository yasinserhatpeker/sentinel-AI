<script setup lang="ts">
/** The SentinelAI owl logo. Static: it stands next to the product name and nowhere else. */
withDefaults(defineProps<{ size?: number }>(), { size: 64 });
</script>

<template>
  <svg class="owl-mark" :width="size" :height="size" viewBox="356 140 146 196" aria-hidden="true">
    <g>
      <path d="M385 222q-17-14-22 6 6 19 22 28M469 222q17-14 22 6-6 19-22 28" fill="var(--color-owl-ink)" stroke="var(--color-owl-ink)" stroke-width="2.5" />
      <ellipse cx="427" cy="263" rx="48" ry="57" fill="var(--color-owl-body)" stroke="var(--color-owl-ink)" stroke-width="3" />
      <path d="M391 216 389 169l27 18M463 216l2-47-27 18" fill="var(--color-owl-body)" stroke="var(--color-owl-ink)" stroke-width="3" stroke-linejoin="round" />
      <circle cx="427" cy="211" r="45" fill="var(--color-owl-body)" stroke="var(--color-owl-ink)" stroke-width="3" />
      <g>
        <ellipse cx="408" cy="213" rx="22" ry="25" fill="var(--color-owl-eye)" /><ellipse cx="447" cy="213" rx="22" ry="25" fill="var(--color-owl-eye)" />
        <circle cx="410" cy="212" r="13" fill="#ffffff" /><circle cx="445" cy="212" r="13" fill="#ffffff" />
        <circle cx="413" cy="212" r="6" fill="var(--color-owl-ink)" /><circle cx="448" cy="212" r="6" fill="var(--color-owl-ink)" />
      </g>
      <path d="m425 229 10 0-5 12Z" fill="var(--color-owl-beak)" stroke="var(--color-owl-eye)" stroke-width="1.5" />
      <path d="M408 315v13m39-13v13" stroke="var(--color-owl-feet)" stroke-width="8" stroke-linecap="round" />
    </g>
  </svg>
</template>

<style scoped>
.owl-mark { flex: none; overflow: visible; }
</style>
