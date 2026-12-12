<script setup lang="ts">
import { computed } from "vue";

import { usePublicPreferences } from "../../composables/public-preferences";
import { defineCopy } from "../../i18n";

/* Light/dark switch in the dashboard top bar (spec dashboard-ui-refresh): one icon button.
   The icon shows the theme you switch to; the label says it in words. */
const copy = defineCopy({
  tr: { toDark: "Koyu temaya geç", toLight: "Açık temaya geç" },
  en: { toDark: "Switch to dark theme", toLight: "Switch to light theme" },
});
const { theme, toggleTheme } = usePublicPreferences();
const label = computed(() => (theme.value === "dark" ? copy().toLight : copy().toDark));
</script>

<template>
  <button type="button" class="dash-icon-btn" :aria-label="label" :title="label" @click="toggleTheme">
    <svg v-if="theme === 'dark'" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round">
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
    </svg>
    <svg v-else viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
      <path d="M20.5 14.1A8.5 8.5 0 1 1 9.9 3.5a6.6 6.6 0 0 0 10.6 10.6Z" />
    </svg>
  </button>
</template>
