<script setup lang="ts">
defineProps<{ theme: "light" | "dark"; locale: "tr" | "en" }>();
defineEmits<{ toggle: [] }>();
</script>

<template>
  <button
    type="button"
    class="grid size-10 shrink-0 place-items-center rounded-lg border border-[#a9c4b3] bg-white text-[#174a37] hover:bg-[#e9f3eb] focus-visible:outline-3 focus-visible:outline-offset-3 focus-visible:outline-amber-400 dark:border-[#668d72] dark:bg-[#0b100d] dark:text-[#e5f4e9] dark:hover:bg-[#264634]"
    :aria-label="theme === 'light' ? (locale === 'tr' ? 'Koyu temaya geç' : 'Switch to dark theme') : (locale === 'tr' ? 'Açık temaya geç' : 'Switch to light theme')"
    :aria-pressed="theme === 'dark'"
    @click="$emit('toggle')"
  >
    <svg v-if="theme === 'light'" aria-hidden="true" class="size-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20.5 13.1A8.5 8.5 0 0 1 10.9 3.5 8.5 8.5 0 1 0 20.5 13.1Z" /></svg>
    <svg v-else aria-hidden="true" class="size-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="4" /><path d="M12 2v2m0 16v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42" /></svg>
  </button>
</template>
