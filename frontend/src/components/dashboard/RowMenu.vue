<script setup lang="ts">
import { useMenuKeys } from "../../composables/menu-keys";
import { nextTick, onBeforeUnmount, onMounted, ref } from "vue";

/* "⋯" menu for row actions (spec dashboard-ui-refresh → Ayarlar): one button per row instead of four.
   Items go in the default slot as .dash-menu-item buttons; any click inside closes the menu. */
defineProps<{ label: string }>();
const open = ref(false);
const root = ref<HTMLElement | null>(null);
const trigger = ref<HTMLButtonElement | null>(null);
const menuKeys = useMenuKeys(root, trigger, open);

function close(returnFocus = false) {
  open.value = false;
  if (returnFocus) void nextTick(() => trigger.value?.focus());
}
function outside(event: PointerEvent) { if (open.value && event.target instanceof Node && !root.value?.contains(event.target)) close(); }
function key(event: KeyboardEvent) { if (event.key === "Escape" && open.value) close(true); }
onMounted(() => { document.addEventListener("pointerdown", outside); document.addEventListener("keydown", key); });
onBeforeUnmount(() => { document.removeEventListener("pointerdown", outside); document.removeEventListener("keydown", key); });
</script>

<template>
  <div ref="root" class="row-menu" @keydown="menuKeys">
    <button ref="trigger" type="button" class="dash-icon-btn" :aria-label="label" aria-haspopup="true" :aria-expanded="open" @click="open = !open">
      <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="currentColor"><circle cx="5" cy="12" r="1.7" /><circle cx="12" cy="12" r="1.7" /><circle cx="19" cy="12" r="1.7" /></svg>
    </button>
    <div v-if="open" class="dash-menu row-menu-list" @click="close()"><slot /></div>
  </div>
</template>

<style scoped>
.row-menu { position: relative; flex: none; }
.row-menu-list { top: calc(100% + 6px); right: 0; min-width: 180px; }
</style>
