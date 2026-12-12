<script setup lang="ts">
import { defineCopy, locale, setLocale } from "../../i18n";

/* Language choice in the dashboard top bar (spec dashboard-ui-refresh): two pressed-state buttons,
   always visible, so switching does not need a menu. */
const copy = defineCopy({
  tr: { label: "Dil", tr: "Türkçe", en: "İngilizce" },
  en: { label: "Language", tr: "Turkish", en: "English" },
});
</script>

<template>
  <div class="lang-switch" role="group" :aria-label="copy().label">
    <button type="button" :aria-pressed="locale === 'tr'" :title="copy().tr" @click="setLocale('tr')"><span aria-hidden="true">TR</span><span class="sr-only">{{ copy().tr }}</span></button>
    <button type="button" :aria-pressed="locale === 'en'" :title="copy().en" @click="setLocale('en')"><span aria-hidden="true">EN</span><span class="sr-only">{{ copy().en }}</span></button>
  </div>
</template>

<style scoped>
.lang-switch { display: inline-flex; flex: none; gap: 2px; padding: 2px; border: 1px solid var(--color-line); border-radius: var(--radius-md); background: var(--color-card); }
.lang-switch button { min-width: 32px; min-height: 26px; padding: 0 8px; border: 0; border-radius: var(--radius-sm); background: transparent; color: var(--color-muted); font: inherit; font-size: var(--text-xs); font-weight: 600; cursor: pointer; }
.lang-switch button[aria-pressed="true"] { background: var(--tint-blue-bg); color: var(--tint-blue-ink); }
@media (hover: hover) { .lang-switch button[aria-pressed="false"]:hover { color: var(--color-ink); } }
</style>
