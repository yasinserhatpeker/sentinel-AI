<script setup lang="ts" generic="T extends string">
import { computed, ref } from "vue";

/** Segmented control with a sliding indicator; arrow keys move between options. */
const props = defineProps<{ options: Array<{ value: T; label: string; count?: number }>; modelValue: T; label: string; tone?: "light" | "dark" }>();
const emit = defineEmits<{ "update:modelValue": [value: T] }>();
const buttons = ref<HTMLButtonElement[]>([]);
const index = computed(() => Math.max(0, props.options.findIndex((option) => option.value === props.modelValue)));

function pick(value: T) { emit("update:modelValue", value); }
function move(step: number) {
  const next = (index.value + step + props.options.length) % props.options.length;
  pick(props.options[next]!.value);
  buttons.value[next]?.focus();
}
</script>

<template>
  <div class="segmented" role="tablist" :aria-label="label" @keydown.right.prevent="move(1)" @keydown.left.prevent="move(-1)">
    <button v-for="option in options" :key="option.value" ref="buttons" type="button" role="tab" :aria-selected="option.value === modelValue" :tabindex="option.value === modelValue ? 0 : -1" @click="pick(option.value)">
      {{ option.label }}<span v-if="option.count !== undefined" class="segmented-count">{{ option.count }}</span>
    </button>
  </div>
</template>

<style scoped>
/* Light segmented control (spec dashboard-ui-refresh): grey track, white chip for the selected option, width by label. */
.segmented { display: inline-flex; gap: 2px; padding: 3px; border-radius: var(--radius-md); background: var(--color-surface-alt); }
.segmented button { display: inline-flex; flex: 1 0 auto; align-items: center; justify-content: center; gap: 6px; min-height: 28px; padding: 0 10px; border: 1px solid transparent; border-radius: var(--radius-sm); background: transparent; color: var(--color-muted); font: inherit; font-size: var(--text-sm); font-weight: 600; white-space: nowrap; cursor: pointer; }
.segmented button[aria-selected="true"] { border-color: var(--color-line); background: var(--color-card); color: var(--color-heading); box-shadow: 0 1px 2px rgba(22, 36, 53, .08); }
@media (hover: hover) { .segmented button:not([aria-selected="true"]):hover { color: var(--color-ink); } }
.segmented-count { color: var(--color-muted); font-size: var(--text-xs); font-weight: 500; font-variant-numeric: tabular-nums; }
@media (max-width: 480px) {
  .segmented { display: flex; width: 100%; }
  .segmented button { flex: 1 1 0; min-width: 0; padding: 0 4px; }
}
</style>
