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
  <div class="segmented" role="tablist" :aria-label="label" :style="{ '--count': options.length, '--index': index }" @keydown.right.prevent="move(1)" @keydown.left.prevent="move(-1)">
    <span class="segmented-slide" aria-hidden="true" />
    <button v-for="option in options" :key="option.value" ref="buttons" type="button" role="tab" :aria-selected="option.value === modelValue" :tabindex="option.value === modelValue ? 0 : -1" @click="pick(option.value)">
      {{ option.label }}<span v-if="option.count !== undefined" class="segmented-count">{{ option.count }}</span>
    </button>
  </div>
</template>

<style scoped>
.segmented { position: relative; display: inline-grid; grid-template-columns: repeat(var(--count), minmax(0, 1fr)); padding: 4px; border: 1px solid var(--color-line); border-radius: 12px; background: var(--color-card); }
.segmented-slide { position: absolute; top: 4px; bottom: 4px; left: 4px; width: calc((100% - 8px) / var(--count)); border-radius: 8px; background: var(--color-heading); transform: translateX(calc(var(--index) * 100%)); transition: transform 300ms cubic-bezier(.2, .8, .2, 1); }
.segmented button { position: relative; z-index: 1; display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-height: 36px; padding: 0 14px; border: 0; border-radius: 8px; background: transparent; color: var(--color-muted); font-size: 13px; font-weight: 600; white-space: nowrap; cursor: pointer; transition: color 200ms ease, background-color 200ms ease; }
.segmented button[aria-selected="true"] { color: var(--color-on-heading); }
@media (hover: hover) { .segmented button:not([aria-selected="true"]):hover { color: var(--color-ink); background: var(--color-surface-alt); } }
.segmented-count { font-size: 12px; opacity: .8; font-variant-numeric: tabular-nums; }
/* On a phone four tabs share the width: the count moves under the label so no tab is clipped. */
@media (max-width: 480px) {
  .segmented { display: grid; width: 100%; }
  .segmented button { flex-direction: column; gap: 0; min-height: 46px; padding: 2px 4px; font-size: 12.5px; line-height: 1.2; }
}
</style>
