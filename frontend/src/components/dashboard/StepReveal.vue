<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";

import { motionReduced } from "../../stores/preferences";

/**
 * Reveals already received suggestion steps a few characters at a time, so the answer
 * reads as Sentinel "writing". Each step is in the DOM once: the part not yet revealed
 * stays in place but transparent, so assistive technology reads the full text and the
 * line height does not jump while it types.
 */
const props = defineProps<{ steps: string[]; revealKey: string }>();
const shown = ref(0);
const total = computed(() => props.steps.reduce((sum, step) => sum + step.length, 0));
let timer: number | undefined;
const revealed = new Set<string>();

function start() {
  window.clearInterval(timer);
  if (motionReduced() || revealed.has(props.revealKey)) { shown.value = total.value; return; }
  revealed.add(props.revealKey);
  shown.value = 0;
  timer = window.setInterval(() => {
    shown.value = Math.min(total.value, shown.value + 3);
    if (shown.value >= total.value) window.clearInterval(timer);
  }, 20);
}
watch(() => props.revealKey, start, { immediate: true });
onBeforeUnmount(() => window.clearInterval(timer));

const visible = computed(() => {
  let left = shown.value;
  return props.steps.map((step) => {
    const text = step.slice(0, Math.max(0, left));
    left -= step.length;
    return { text, rest: step.slice(text.length), done: text.length === step.length, started: text.length > 0 };
  });
});
</script>

<template>
  <ol class="step-reveal">
    <li v-for="(step, index) in steps" :key="index" :class="{ 'is-hidden': !visible[index]?.started }">
      <span class="step-n" aria-hidden="true">{{ index + 1 }}</span>
      <span>{{ visible[index]?.text }}<i v-if="visible[index]?.started && !visible[index]?.done" class="step-caret" aria-hidden="true" /><span class="step-rest">{{ visible[index]?.rest }}</span></span>
    </li>
  </ol>
</template>

<style scoped>
.step-reveal { display: grid; gap: 12px; margin: 0; padding: 0; list-style: none; }
.step-reveal li { display: grid; grid-template-columns: 22px minmax(0, 1fr); gap: 10px; align-items: start; line-height: 1.55; transition: opacity 200ms ease; }
.step-reveal li.is-hidden { opacity: 0; }
.step-n { display: grid; width: 22px; height: 22px; place-items: center; border-radius: 50%; background: var(--color-card); color: var(--tint-violet-ink); font-size: var(--text-xs); font-weight: 700; }
.step-rest { color: transparent; }
.step-caret { display: inline-block; width: 7px; height: 1em; margin-left: 2px; vertical-align: -2px; background: var(--tint-violet-mark); animation: dash-pulse .6s steps(2) infinite; }
</style>
