<script setup lang="ts">
import { defineCopy } from "../../i18n";
import { ref, watch } from "vue";

const props = defineProps<{ open: boolean; title: string; confirmLabel: string; cancelLabel?: string }>();
const emit = defineEmits<{ confirm: []; cancel: [] }>();
const dialog = ref<HTMLDialogElement | null>(null);

// The native <dialog> gives focus trapping, Escape-to-close and an inert background.
watch(() => props.open, (open) => {
  if (!dialog.value) return;
  if (open && !dialog.value.open) dialog.value.showModal();
  if (!open && dialog.value.open) dialog.value.close();
});

const copy = defineCopy({ tr: { cancel: "Vazgeç" }, en: { cancel: "Cancel" } });
</script>

<template>
  <dialog ref="dialog" class="confirm-dialog" aria-labelledby="confirm-title" @cancel.prevent="emit('cancel')">
    <h2 id="confirm-title">{{ title }}</h2>
    <div class="confirm-body"><slot /></div>
    <div class="confirm-actions">
      <button type="button" class="confirm-cancel" autofocus @click="emit('cancel')">{{ cancelLabel ?? copy().cancel }}</button>
      <button type="button" class="confirm-ok" @click="emit('confirm')">{{ confirmLabel }}</button>
    </div>
  </dialog>
</template>

<style scoped>
.confirm-dialog { width: min(92vw, 460px); margin: auto; padding: 24px; border: 1px solid var(--color-line); border-radius: var(--radius-lg); background: var(--color-card); color: var(--color-ink); box-shadow: 0 30px 60px -20px rgba(8, 18, 31, .45); }
.confirm-dialog[open] { animation: confirm-pop 220ms cubic-bezier(.2, .8, .2, 1); }
.confirm-dialog[open]::backdrop { animation: confirm-fade 200ms ease; }
@keyframes confirm-pop { from { opacity: 0; transform: translateY(8px) scale(.96); } }
@keyframes confirm-fade { from { opacity: 0; } }
@media (prefers-reduced-motion: reduce) { .confirm-dialog[open], .confirm-dialog[open]::backdrop { animation: none; } }
.confirm-dialog::backdrop { background: rgba(11, 20, 34, .45); }
.confirm-dialog h2 { margin: 0; color: var(--color-heading); font-size: var(--text-lg); }
.confirm-body { margin: 10px 0 20px; color: var(--color-muted); font-size: var(--text-base); line-height: 1.5; }
.confirm-actions { display: flex; justify-content: flex-end; gap: 10px; }
.confirm-actions button { min-height: 42px; padding: 0 16px; border-radius: var(--radius-md); font-weight: 700; }
.confirm-cancel { border: 1px solid var(--color-control-line); background: var(--color-card); color: var(--color-ink); }
.confirm-ok { border: 1px solid var(--color-primary); background: var(--color-primary); color: var(--color-on-primary); }
.confirm-actions button:focus-visible { outline: 3px solid var(--color-focus); outline-offset: 2px; }
</style>
