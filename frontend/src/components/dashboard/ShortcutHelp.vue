<script setup lang="ts">
import { computed, ref, watch } from "vue";

import { defineCopy } from "../../i18n";
import { navLabels, type NavKey } from "../../i18n/nav";

/* The "?" shortcut list (spec dashboard-ui-refresh, AC14). Native dialog: focus stays inside, Escape closes. */
const props = defineProps<{ open: boolean }>();
const emit = defineEmits<{ close: [] }>();

const copy = defineCopy({
  tr: { title: "Klavye kısayolları", go: "Sayfaya git", list: "Listede", search: "Ara veya git", down: "Sonraki olay", up: "Önceki olay", help: "Bu liste", close: "Kapat", then: "sonra" },
  en: { title: "Keyboard shortcuts", go: "Go to a page", list: "In lists", search: "Search or go to", down: "Next incident", up: "Previous incident", help: "This list", close: "Close", then: "then" },
});
const pages: Array<[string, NavKey]> = [["o", "overview"], ["s", "service"], ["i", "incidents"], ["n", "notifications"], ["e", "experiments"], ["k", "setup"], ["a", "settings"], ["h", "history"]];
const isMac = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform);
const rows = computed(() => pages.map(([key, nav]) => ({ key, label: navLabels()[nav] })));

const dialog = ref<HTMLDialogElement | null>(null);
watch(() => props.open, (open) => {
  if (!dialog.value) return;
  if (open && !dialog.value.open) dialog.value.showModal();
  if (!open && dialog.value.open) dialog.value.close();
});
</script>

<template>
  <dialog ref="dialog" class="keys-dialog" aria-labelledby="keys-title" @close="emit('close')" @click.self="emit('close')">
    <header class="keys-head">
      <h2 id="keys-title">{{ copy().title }}</h2>
      <button type="button" class="dash-icon-btn" :aria-label="copy().close" @click="emit('close')">
        <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" /></svg>
      </button>
    </header>
    <div class="keys-body">
      <section>
        <h3>{{ copy().go }}</h3>
        <dl>
          <div v-for="row in rows" :key="row.key"><dt><kbd>g</kbd> {{ copy().then }} <kbd>{{ row.key }}</kbd></dt><dd>{{ row.label }}</dd></div>
        </dl>
      </section>
      <section>
        <h3>{{ copy().list }}</h3>
        <dl>
          <div><dt><kbd>j</kbd></dt><dd>{{ copy().down }}</dd></div>
          <div><dt><kbd>k</kbd></dt><dd>{{ copy().up }}</dd></div>
          <div><dt><kbd>{{ isMac ? "⌘" : "Ctrl" }}</kbd> <kbd>K</kbd></dt><dd>{{ copy().search }}</dd></div>
          <div><dt><kbd>?</kbd></dt><dd>{{ copy().help }}</dd></div>
        </dl>
      </section>
    </div>
  </dialog>
</template>

<style scoped>
.keys-dialog { width: min(560px, calc(100vw - 32px)); padding: 0; border: 1px solid var(--color-line); border-radius: var(--radius-lg); background: var(--color-card); color: var(--color-ink); box-shadow: var(--shadow-float); }
.keys-dialog::backdrop { background: rgba(15, 23, 42, .35); }
.keys-head { display: flex; align-items: center; justify-content: space-between; padding: 12px 12px 12px 18px; border-bottom: 1px solid var(--color-line); }
.keys-head h2 { margin: 0; color: var(--color-heading); font-size: var(--text-md); font-weight: 600; }
.keys-body { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; padding: 16px 18px 20px; }
.keys-body h3 { margin: 0 0 8px; color: var(--color-muted); font-size: var(--text-xs); font-weight: 600; }
.keys-body dl { display: grid; gap: 8px; margin: 0; padding: 0; border: 0; }
.keys-body dl div { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.keys-body dt { color: var(--color-muted); font-size: var(--text-sm); white-space: nowrap; }
.keys-body dd { margin: 0; color: var(--color-ink); font-size: var(--text-sm); text-align: right; }
kbd { display: inline-grid; min-width: 22px; place-items: center; padding: 1px 6px; border: 1px solid var(--color-line); border-bottom-width: 2px; border-radius: var(--radius-sm); background: var(--color-surface); color: var(--color-heading); font: inherit; font-size: var(--text-xs); font-weight: 600; }
@media (max-width: 560px) { .keys-body { grid-template-columns: 1fr; } }
</style>
