<script setup lang="ts">
/** Bottom toast with a timer bar; "Geri al" appears only while an undo is possible. */
defineProps<{ message: string; undoable: boolean; durationMs: number }>();
const emit = defineEmits<{ undo: [] }>();
</script>

<template>
  <Transition name="toast">
    <div v-if="message" class="undo-toast" role="status">
      <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><path d="m4 9.5 3 3 7-7" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" /></svg>
      <span>{{ message }}</span>
      <button v-if="undoable" type="button" @click="emit('undo')">Geri al</button>
      <i :key="message" aria-hidden="true" :style="{ animationDuration: `${durationMs}ms` }" />
    </div>
  </Transition>
</template>

<style scoped>
.undo-toast { position: fixed; left: 50%; bottom: 28px; z-index: 80; display: flex; align-items: center; gap: 12px; min-height: 52px; padding: 0 10px 0 16px; overflow: hidden; border-radius: 12px; background: #17283c; color: #f3f7fd; font-size: 14px; box-shadow: 0 18px 40px -18px rgba(8, 18, 31, .7); transform: translateX(-50%); }
.undo-toast svg { color: #9fd3bd; }
.undo-toast button { min-height: 36px; padding: 0 12px; border: 0; border-radius: 8px; background: rgba(255, 255, 255, .1); color: #fff; font-weight: 650; cursor: pointer; }
.undo-toast button:hover { background: rgba(255, 255, 255, .18); }
.undo-toast i { position: absolute; left: 0; bottom: 0; height: 3px; width: 100%; background: #7fb2e5; transform-origin: left; animation: toast-timer linear forwards; }
.toast-enter-active, .toast-leave-active { transition: opacity 220ms ease, transform 260ms cubic-bezier(.2, .8, .2, 1); }
.toast-enter-from, .toast-leave-to { opacity: 0; transform: translate(-50%, 14px); }
@keyframes toast-timer { to { transform: scaleX(0); } }
@media (prefers-reduced-motion: reduce) { .undo-toast i { animation: none; } .toast-enter-active, .toast-leave-active { transition: none; } }
</style>
