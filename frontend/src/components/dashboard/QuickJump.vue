<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";

import { defineCopy } from "../../i18n";
import { navLabels, type NavKey } from "../../i18n/nav";
import { incidentShortTitle, statusLabel } from "../../incidents/sentinel-finding";
import { useIncidentsStore } from "../../stores/incidents";
import { useOverviewStore } from "../../stores/overview";

/* "Search and go" in the top bar (spec dashboard-ui-refresh, after Datadog's ⌘K): one box that
   jumps to a page, a service or a recent incident. It reads only what the dashboard already loaded. */
const props = defineProps<{ pages: Array<{ nav: NavKey; to: string }> }>();

const copy = defineCopy({
  tr: {
    open: "Ara veya git", placeholder: "Sayfa, servis ya da olay ara", label: "Ara ve git",
    pages: "Sayfalar", services: "Servisler", incidents: "Son olaylar", none: "Eşleşen bir şey yok.",
    hint: "↑↓ seç · Enter git · Esc kapat",
  },
  en: {
    open: "Search or go to", placeholder: "Search pages, services or incidents", label: "Search and go",
    pages: "Pages", services: "Services", incidents: "Recent incidents", none: "Nothing matches.",
    hint: "↑↓ select · Enter go · Esc close",
  },
});

const router = useRouter();
const overview = useOverviewStore();
const incidents = useIncidentsStore();
const dialog = ref<HTMLDialogElement | null>(null);
const input = ref<HTMLInputElement | null>(null);
const query = ref("");
const active = ref(0);
const isMac = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform);

interface Item { key: string; group: "pages" | "services" | "incidents"; label: string; meta?: string; to: string }
const everything = computed<Item[]>(() => [
  ...props.pages.map((page) => ({ key: `p-${page.nav}`, group: "pages" as const, label: navLabels()[page.nav], to: page.to })),
  ...(overview.data?.services ?? []).map((item) => ({ key: `s-${item.service}`, group: "services" as const, label: item.service, to: `/servisler/${encodeURIComponent(item.service)}` })),
  ...incidents.list.slice(0, 6).map((item) => ({ key: `i-${item.id}`, group: "incidents" as const, label: incidentShortTitle(item), meta: statusLabel(item.status), to: `/olaylar/${item.id}` })),
]);
const fold = (text: string) => text.toLocaleLowerCase("tr").normalize("NFD").replace(/[̀-ͯ]/g, "");
const results = computed(() => {
  const words = fold(query.value).split(/\s+/).filter(Boolean);
  return everything.value.filter((item) => words.every((word) => fold(`${item.label} ${item.meta ?? ""}`).includes(word)));
});
const groups = computed(() => (["pages", "services", "incidents"] as const)
  .map((group) => ({ group, items: results.value.filter((item) => item.group === group) }))
  .filter((entry) => entry.items.length));
watch(query, () => { active.value = 0; });

function show() {
  if (!dialog.value || dialog.value.open) return;
  query.value = "";
  active.value = 0;
  if (!incidents.loaded && !incidents.loading) void incidents.loadList().catch(() => undefined);
  dialog.value.showModal();
  void nextTick(() => input.value?.focus());
}
function hide() { if (dialog.value?.open) dialog.value.close(); }
function go(item: Item | undefined) {
  if (!item) return;
  hide();
  void router.push(item.to);
}
function onKey(event: KeyboardEvent) {
  const count = results.value.length;
  if (event.key === "ArrowDown" && count) { event.preventDefault(); active.value = (active.value + 1) % count; }
  else if (event.key === "ArrowUp" && count) { event.preventDefault(); active.value = (active.value - 1 + count) % count; }
  else if (event.key === "Enter") { event.preventDefault(); go(results.value[active.value]); }
}
watch(active, (index) => { void nextTick(() => dialog.value?.querySelector(`[data-index="${index}"]`)?.scrollIntoView({ block: "nearest" })); });
function shortcut(event: KeyboardEvent) {
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") { event.preventDefault(); show(); }
}
onMounted(() => document.addEventListener("keydown", shortcut));
onBeforeUnmount(() => document.removeEventListener("keydown", shortcut));
</script>

<template>
  <button type="button" class="jump-trigger" :aria-label="copy().label" aria-haspopup="dialog" @click="show">
    <svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true"><circle cx="7" cy="7" r="4.5" fill="none" stroke="currentColor" stroke-width="1.5" /><path d="M10.5 10.5L14 14" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" /></svg>
    <span class="jump-text">{{ copy().open }}</span>
    <kbd aria-hidden="true">{{ isMac ? "⌘" : "Ctrl" }} K</kbd>
  </button>
  <dialog ref="dialog" class="jump-dialog" :aria-label="copy().label" @click.self="hide">
    <div class="jump-panel">
      <div class="jump-field">
        <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><circle cx="7" cy="7" r="4.5" fill="none" stroke="currentColor" stroke-width="1.5" /><path d="M10.5 10.5L14 14" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" /></svg>
        <input ref="input" v-model="query" type="search" role="combobox" aria-autocomplete="list" aria-controls="jump-results" :aria-expanded="true" :aria-activedescendant="results.length ? `jump-${active}` : undefined" :placeholder="copy().placeholder" autocomplete="off" @keydown="onKey" />
      </div>
      <div id="jump-results" class="jump-results" role="listbox" :aria-label="copy().label">
        <p v-if="!results.length" class="jump-none">{{ copy().none }}</p>
        <div v-for="entry in groups" :key="entry.group" role="group" :aria-label="copy()[entry.group]">
          <p class="jump-group" aria-hidden="true">{{ copy()[entry.group] }}</p>
          <div v-for="item in entry.items" :id="`jump-${results.indexOf(item)}`" :key="item.key" class="jump-item" role="option" :data-index="results.indexOf(item)" :aria-selected="results.indexOf(item) === active" @click="go(item)" @pointermove="active = results.indexOf(item)">
            <span>{{ item.label }}</span><small v-if="item.meta">{{ item.meta }}</small>
          </div>
        </div>
      </div>
      <p class="jump-hint" aria-hidden="true">{{ copy().hint }}</p>
    </div>
  </dialog>
</template>

<style scoped>
.jump-trigger { display: flex; width: min(340px, 100%); min-height: 34px; align-items: center; gap: 8px; padding: 0 8px 0 10px; border: 1px solid var(--color-line); border-radius: var(--radius-md); background: var(--color-surface); color: var(--color-muted); font: inherit; font-size: var(--text-sm); text-align: left; cursor: pointer; }
@media (hover: hover) { .jump-trigger:hover { border-color: var(--color-control-line); color: var(--color-ink); } }
.jump-text { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
kbd { padding: 1px 6px; border: 1px solid var(--color-line); border-radius: var(--radius-sm); background: var(--color-card); color: var(--color-muted); font: inherit; font-size: var(--text-xs); }
.jump-dialog { width: min(560px, calc(100vw - 32px)); max-height: min(520px, calc(100vh - 120px)); margin: 12vh auto auto; padding: 0; border: 1px solid var(--color-line); border-radius: var(--radius-lg); background: var(--color-card); color: var(--color-ink); box-shadow: var(--shadow-float); }
.jump-dialog::backdrop { background: rgba(15, 23, 42, .35); }
.jump-panel { display: grid; grid-template-rows: auto minmax(0, 1fr) auto; max-height: inherit; }
.jump-field { display: flex; align-items: center; gap: 10px; padding: 0 14px; border-bottom: 1px solid var(--color-line); color: var(--color-muted); }
.jump-field input { flex: 1; min-height: 48px; border: 0; outline: 0; background: transparent; color: var(--color-heading); font: inherit; font-size: var(--text-base); }
.dash-shell .jump-field input:focus-visible { outline: none; }
.jump-results { overflow-y: auto; padding: 6px; }
.jump-group { margin: 8px 8px 4px; color: var(--color-muted); font-size: var(--text-xs); font-weight: 600; }
.jump-item { display: flex; min-height: 36px; align-items: center; justify-content: space-between; gap: 12px; padding: 0 10px; border-radius: var(--radius-md); cursor: pointer; }
.jump-item span { overflow: hidden; color: var(--color-heading); text-overflow: ellipsis; white-space: nowrap; }
.jump-item small { flex: none; color: var(--color-muted); font-size: var(--text-xs); }
.jump-item[aria-selected="true"] { background: var(--tint-blue-bg); }
.jump-none { margin: 0; padding: 18px 10px; color: var(--color-muted); }
.jump-hint { margin: 0; padding: 8px 14px; border-top: 1px solid var(--color-line); color: var(--color-muted); font-size: var(--text-xs); }
@media (max-width: 820px) { .jump-text, kbd { display: none; } .jump-trigger { width: 34px; justify-content: center; padding: 0; } }
</style>
