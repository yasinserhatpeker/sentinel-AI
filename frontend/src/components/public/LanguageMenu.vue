<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref } from "vue";

import { useExclusiveMenu } from "../../composables/exclusive-menu";

const props = defineProps<{ locale: "tr" | "en" }>();
const emit = defineEmits<{ change: [locale: "tr" | "en"] }>();
const open = ref(false);
const root = ref<HTMLElement | null>(null);
const firstOption = ref<HTMLButtonElement | null>(null);
const trigger = ref<HTMLButtonElement | null>(null);
useExclusiveMenu(open);

async function toggle() {
  open.value = !open.value;
  if (open.value) {
    await nextTick();
    const selected = root.value?.querySelector<HTMLButtonElement>('[role="menuitemradio"][aria-checked="true"]');
    (selected ?? firstOption.value)?.focus();
  }
}

function choose(locale: "tr" | "en") {
  emit("change", locale);
  open.value = false;
  trigger.value?.focus();
}

function onPointerDown(event: PointerEvent) {
  if (root.value && !root.value.contains(event.target as Node)) open.value = false;
}

function onKeyDown(event: KeyboardEvent) {
  if (!open.value) return;
  if (event.key === "Escape") {
    open.value = false;
    trigger.value?.focus();
  } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
    const options = Array.from(root.value?.querySelectorAll<HTMLButtonElement>('[role="menuitemradio"]') ?? []);
    const current = options.indexOf(document.activeElement as HTMLButtonElement);
    options[(current + (event.key === "ArrowDown" ? 1 : options.length - 1)) % options.length]?.focus();
    event.preventDefault();
  }
}

function onFocusOut(event: FocusEvent) {
  if (root.value && !root.value.contains(event.relatedTarget as Node | null)) open.value = false;
}

onMounted(() => {
  document.addEventListener("pointerdown", onPointerDown);
  document.addEventListener("keydown", onKeyDown);
});
onBeforeUnmount(() => {
  document.removeEventListener("pointerdown", onPointerDown);
  document.removeEventListener("keydown", onKeyDown);
});
</script>

<template>
  <div ref="root" class="relative shrink-0" @focusout="onFocusOut">
    <button ref="trigger" type="button" class="flex min-h-10 items-center gap-2 rounded-lg border border-control-line bg-control px-3 text-sm font-semibold text-heading hover:bg-control-hover focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-focus" aria-haspopup="menu" :aria-expanded="open" :aria-label="locale === 'tr' ? 'Dil: Türkçe' : 'Language: English'" @click="toggle">
      <svg class="size-4" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3Z" /></svg>
      <span aria-hidden="true">{{ locale === 'tr' ? 'TR' : 'EN' }}</span>
      <svg class="size-4 transition-transform duration-200" :class="{ 'rotate-180': open }" aria-hidden="true" viewBox="0 0 16 16" fill="none"><path d="m3.5 6 4.5 4 4.5-4" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.7" /></svg>
    </button>
    <div v-if="open" class="absolute right-0 z-50 mt-2 min-w-36 overflow-hidden rounded-lg border border-line bg-card p-1 shadow-[0_16px_32px_rgba(13,30,50,.18)]" role="menu" :aria-label="locale === 'tr' ? 'Dil seçimi' : 'Choose language'">
      <button ref="firstOption" type="button" role="menuitemradio" :aria-checked="locale === 'tr'" class="flex min-h-10 w-full items-center justify-between rounded-md px-3 text-left text-sm text-heading hover:bg-control-hover focus-visible:outline-2 focus-visible:outline-focus" @click="choose('tr')">Türkçe <span v-if="locale === 'tr'" aria-hidden="true">✓</span></button>
      <button type="button" role="menuitemradio" :aria-checked="locale === 'en'" class="flex min-h-10 w-full items-center justify-between rounded-md px-3 text-left text-sm text-heading hover:bg-control-hover focus-visible:outline-2 focus-visible:outline-focus" @click="choose('en')">English <span v-if="locale === 'en'" aria-hidden="true">✓</span></button>
    </div>
  </div>
</template>
