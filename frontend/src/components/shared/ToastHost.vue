<script setup lang="ts">
import { defineCopy } from "../../i18n";
import { computed, onMounted } from "vue";

import { useToastStore, type Toast } from "../../stores/toast";

const toasts = useToastStore();
onMounted(() => toasts.consumeFlash());
// Errors are announced at once; other results wait for the screen reader to finish.
const errors = computed(() => toasts.items.filter((item) => item.variant === "error"));
const others = computed(() => toasts.items.filter((item) => item.variant !== "error"));
const regions = computed(() => [
  { key: "alert", role: "alert", live: "assertive", items: errors.value },
  { key: "status", role: "status", live: "polite", items: others.value },
] as const);

const timerStyle = (toast: Toast) => ({ animationDuration: `${toast.durationMs}ms`, animationPlayState: toast.paused ? "paused" : "running" });

const copy = defineCopy({ tr: { close: "Bildirimi kapat" }, en: { close: "Dismiss notification" } });
</script>

<template>
  <div class="toast-host">
    <div v-for="region in regions" :key="region.key" class="toast-region" :role="region.role" :aria-live="region.live" aria-atomic="false">
      <TransitionGroup name="toast" tag="div" class="toast-stack">
        <div
          v-for="toast in region.items"
          :key="toast.id"
          class="toast"
          :class="`toast--${toast.variant}`"
          @mouseenter="toasts.pause(toast.id)"
          @mouseleave="toasts.resume(toast.id)"
          @focusin="toasts.pause(toast.id)"
          @focusout="toasts.resume(toast.id)"
        >
          <svg class="toast-icon" viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="9.25" />
            <path v-if="toast.variant === 'error'" d="M12 7.5v5.5M12 16.4v.1" />
            <path v-else-if="toast.variant === 'success'" d="m8 12.2 2.7 2.7L16.2 9.4" />
            <path v-else d="M12 11v5.5M12 7.6v.1" />
          </svg>
          <p class="toast-message">{{ toast.message }}</p>
          <button v-if="toast.action" type="button" class="toast-action" @click="toasts.runAction(toast.id)">{{ toast.action.label }}</button>
          <button type="button" class="toast-close" :aria-label="copy().close" @click="toasts.dismiss(toast.id)">
            <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m7 7 10 10M17 7 7 17" /></svg>
          </button>
          <i class="toast-timer" aria-hidden="true" :style="timerStyle(toast)" />
        </div>
      </TransitionGroup>
    </div>
  </div>
</template>

<style scoped>
.toast-host { position: fixed; top: 16px; right: 16px; z-index: 120; display: grid; gap: 10px; width: min(420px, calc(100vw - 32px)); pointer-events: none; }
.toast-region, .toast-stack { display: grid; gap: 10px; }
.toast-region:empty { display: none; }
.toast { --toast-bg: var(--color-toast-info-bg); --toast-ink: var(--color-toast-info-ink); --toast-line: var(--color-toast-info-line); position: relative; display: flex; align-items: center; gap: 12px; min-height: 60px; padding: 12px 10px 14px 16px; overflow: hidden; border: 1px solid var(--toast-line); border-radius: 12px; background: var(--toast-bg); color: var(--toast-ink); box-shadow: 0 12px 28px -14px rgba(16, 24, 40, .35); pointer-events: auto; }
.toast--error { --toast-bg: var(--color-toast-error-bg); --toast-ink: var(--color-toast-error-ink); --toast-line: var(--color-toast-error-line); }
.toast--success { --toast-bg: var(--color-toast-success-bg); --toast-ink: var(--color-toast-success-ink); --toast-line: var(--color-toast-success-line); }
.toast-icon { flex: none; }
.toast-message { flex: 1; min-width: 0; margin: 0; font-size: 15px; font-weight: 500; line-height: 1.45; }
.toast-action { flex: none; min-height: 34px; padding: 0 12px; border: 1px solid var(--toast-line); border-radius: 8px; background: transparent; color: var(--toast-ink); font-size: 14px; font-weight: 650; cursor: pointer; }
@media (hover: hover) { .toast-action:hover { background: color-mix(in srgb, var(--toast-ink) 8%, transparent); } }
.toast-close { display: grid; flex: none; width: 34px; height: 34px; place-items: center; border: 0; border-radius: 8px; background: transparent; color: var(--toast-ink); cursor: pointer; }
@media (hover: hover) { .toast-close:hover { background: color-mix(in srgb, var(--toast-ink) 10%, transparent); } }
.toast-action:focus-visible, .toast-close:focus-visible { outline: 3px solid var(--color-focus); outline-offset: 1px; }
.toast-timer { position: absolute; left: 0; bottom: 0; width: 100%; height: 3px; background: var(--toast-ink); transform-origin: left; animation: toast-timer linear forwards; }
.toast-enter-active { transition: opacity 220ms ease, transform 300ms cubic-bezier(.2, .8, .2, 1); }
.toast-leave-active { transition: opacity 180ms ease; }
.toast-enter-from { opacity: 0; transform: translateX(24px); }
.toast-leave-to { opacity: 0; }
.toast-move { transition: transform 220ms ease; }
@keyframes toast-timer { to { transform: scaleX(0); } }
@media (prefers-reduced-motion: reduce) {
  .toast-timer { animation: none; }
  .toast-enter-active, .toast-leave-active, .toast-move { transition: none; }
}
</style>
