<script setup lang="ts">
import { defineCopy } from "../../i18n";
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue";
import { useRouter } from "vue-router";

import { useTourStore } from "../../stores/tour";

/**
 * First-visit tour. Dims the page, cuts a hole around the sidebar item of the current
 * step and shows Sentinel's card beside it. Below 820 px the card is centred instead.
 */
const tour = useTourStore();
const router = useRouter();
const card = ref<HTMLElement | null>(null);
const primary = ref<HTMLButtonElement | null>(null);
const rect = ref<{ x: number; y: number; w: number; h: number } | null>(null);
const narrow = ref(false);
let returnFocus: HTMLElement | null = null;
const pad = 6;

function measure() {
  narrow.value = window.innerWidth < 820;
  const target = tour.step ? document.querySelector<HTMLElement>(`[data-tour="${tour.step.target}"]`) : null;
  if (narrow.value || !target) { rect.value = null; return; }
  const box = target.getBoundingClientRect();
  rect.value = { x: box.left - pad, y: box.top - pad, w: box.width + pad * 2, h: box.height + pad * 2 };
}

const cardStyle = computed(() => {
  if (!rect.value) return {};
  const top = Math.min(Math.max(16, rect.value.y - 24), window.innerHeight - 300);
  return { left: `${rect.value.x + rect.value.w + 22}px`, top: `${top}px`, "--tail-top": `${rect.value.y + rect.value.h / 2 - top}px` };
});

watch(() => tour.open, async (open) => {
  if (open) {
    returnFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    window.addEventListener("resize", measure);
    window.addEventListener("scroll", measure, true);
  } else {
    window.removeEventListener("resize", measure);
    window.removeEventListener("scroll", measure, true);
    returnFocus?.focus?.();
    returnFocus = null;
  }
}, { immediate: true });
watch(() => tour.index, async () => {
  if (!tour.open) return;
  await nextTick();
  measure();
  primary.value?.focus();
}, { immediate: true });
onBeforeUnmount(() => {
  window.removeEventListener("resize", measure);
  window.removeEventListener("scroll", measure, true);
});

function trap(event: KeyboardEvent) {
  if (event.key !== "Tab" || !card.value) return;
  const items = [...card.value.querySelectorAll<HTMLElement>("button, a[href]")];
  if (!items.length) return;
  const first = items[0]!;
  const last = items[items.length - 1]!;
  if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
  else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
}
function openPage(to: string) {
  tour.finish();
  void router.push(to);
}

const copy = defineCopy({
  tr: { skip: "Turu geç", back: "Geri", finish: "Bitir", next: "İleri" },
  en: { skip: "Skip tour", back: "Back", finish: "Finish", next: "Next" },
});
</script>

<template>
  <Teleport to="body">
    <Transition name="tour">
      <div v-if="tour.open && tour.step" class="tour" @keydown.esc.prevent="tour.finish()" @keydown.right.prevent="tour.next()" @keydown.left.prevent="tour.back()" @keydown="trap">
        <svg class="tour-dim" aria-hidden="true" @click="tour.finish()">
          <defs>
            <mask id="tour-hole">
              <rect width="100%" height="100%" fill="#fff" />
              <rect v-if="rect" class="tour-hole" :x="rect.x" :y="rect.y" :width="rect.w" :height="rect.h" rx="12" fill="#000" />
            </mask>
          </defs>
          <rect width="100%" height="100%" fill="rgba(11, 20, 34, .55)" mask="url(#tour-hole)" />
          <rect v-if="rect" class="tour-ring" :x="rect.x" :y="rect.y" :width="rect.w" :height="rect.h" rx="12" />
        </svg>
        <div ref="card" :key="tour.step.id" class="tour-card" :class="{ 'is-centred': !rect, 'has-tail': rect }" :style="cardStyle" role="dialog" aria-modal="true" aria-labelledby="tour-title" aria-describedby="tour-text">
          <div class="tour-head">
            <div>
              <span class="tour-count">{{ (tour.index ?? 0) + 1 }} / {{ tour.total }}</span>
              <h2 id="tour-title">{{ tour.step.title }}</h2>
            </div>
          </div>
          <p id="tour-text">{{ tour.step.text }}</p>
          <div class="tour-dots" aria-hidden="true"><i v-for="n in tour.total" :key="n" :class="{ on: n - 1 === tour.index }" /></div>
          <div class="tour-actions">
            <button type="button" class="tour-skip" @click="tour.finish()">{{ copy().skip }}</button>
            <span class="tour-spacer" />
            <button v-if="tour.step.link" type="button" class="tour-link" @click="openPage(tour.step.link.to)">{{ tour.step.link.label }}</button>
            <button v-if="(tour.index ?? 0) > 0" type="button" class="dash-btn dash-btn--quiet tour-btn" @click="tour.back()">{{ copy().back }}</button>
            <button ref="primary" type="button" class="dash-btn tour-btn" @click="tour.next()">{{ (tour.index ?? 0) + 1 === tour.total ? copy().finish : copy().next }} <span class="dash-arrow" aria-hidden="true">→</span></button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.tour { position: fixed; inset: 0; z-index: 200; }
.tour-dim { position: absolute; inset: 0; width: 100%; height: 100%; }
.tour-hole, .tour-ring { transition: x 320ms cubic-bezier(.2, .8, .2, 1), y 320ms cubic-bezier(.2, .8, .2, 1), width 320ms ease, height 320ms ease; }
.tour-ring { fill: none; stroke: #f0b27a; stroke-width: 2; animation: tour-ring 1.6s ease-in-out infinite alternate; }
.tour-card { position: absolute; display: grid; gap: 14px; width: min(380px, calc(100vw - 32px)); box-sizing: border-box; padding: 22px; border-radius: var(--radius-lg); background: var(--color-card); color: var(--color-ink); box-shadow: 0 30px 60px -20px rgba(8, 18, 31, .55); animation: tour-pop 260ms cubic-bezier(.2, .8, .2, 1); }
.tour-card.has-tail::before { content: ""; position: absolute; left: -7px; top: var(--tail-top); width: 14px; height: 14px; margin-top: -7px; border-radius: var(--radius-sm); background: var(--color-card); transform: rotate(45deg); }
.tour-card.is-centred { left: 50%; top: 50%; transform: translate(-50%, -50%); animation: none; }
.tour-head { display: flex; align-items: center; gap: 12px; }
.tour-count { color: var(--color-muted); font-size: var(--text-xs); font-weight: 600; }
.tour-head h2 { margin: 2px 0 0; color: var(--color-heading); font-size: var(--text-lg); font-weight: 650; }
.tour-card p { margin: 0; color: var(--color-heading); font-weight: 500; letter-spacing: -.01em; font-size: var(--text-md); line-height: 1.45; }
.tour-dots { display: flex; gap: 5px; }
.tour-dots i { width: 6px; height: 6px; border-radius: var(--radius-sm); background: var(--color-line); transition: width 260ms ease, background-color 260ms ease; }
.tour-dots i.on { width: 18px; background: var(--color-primary); }
.tour-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.tour-spacer { flex: 1; }
.tour-skip, .tour-link { min-height: 40px; padding: 0 6px; border: 0; background: none; color: var(--color-muted); font-size: var(--text-base); font-weight: 600; cursor: pointer; }
.tour-link { color: var(--color-link); }
@media (hover: hover) { .tour-skip:hover, .tour-link:hover { color: var(--color-ink); } }
.tour-btn { min-height: 40px; padding: 0 14px; }
.tour :is(button):focus-visible { outline: 3px solid var(--color-focus); outline-offset: 2px; }
.tour-enter-active, .tour-leave-active { transition: opacity 220ms ease; }
.tour-enter-from, .tour-leave-to { opacity: 0; }
@keyframes tour-pop { from { opacity: 0; transform: translateX(-8px) scale(.97); } }
@keyframes tour-ring { to { stroke-opacity: .35; } }
@media (prefers-reduced-motion: reduce) {
  .tour-card, .tour-ring { animation: none; }
  .tour-hole, .tour-ring, .tour-dots i, .tour-enter-active, .tour-leave-active { transition: none; }
}
</style>
