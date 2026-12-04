<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";

import { TRANSITION_LABELS, hideDelay, showDelay } from "../composables/auth-transition";
import { usePublicPreferences } from "../composables/public-preferences";
import { useSessionStore, type AuthTransition } from "../stores/session";
import OwlMark from "./dashboard/OwlMark.vue";

const session = useSessionStore();
const { theme } = usePublicPreferences();

const shown = ref<AuthTransition>(null);
const visible = ref(false);
let shownAt = 0;
let showTimer: number | undefined;
let hideTimer: number | undefined;

const label = computed(() => (shown.value ? TRANSITION_LABELS[shown.value] : ""));
// Sign-out lands on the public page, which may be dark; the dashboard and login are light.
const dark = computed(() => shown.value === "signing-out" && theme.value === "dark");

function clearTimers() {
  window.clearTimeout(showTimer);
  window.clearTimeout(hideTimer);
  showTimer = hideTimer = undefined;
}

watch(() => session.transition, (step, previous) => {
  if (step) {
    window.clearTimeout(hideTimer);
    hideTimer = undefined;
    shown.value = step;
    if (visible.value || showTimer !== undefined) return;
    const show = () => { showTimer = undefined; visible.value = true; shownAt = Date.now(); };
    const delay = showDelay(step);
    if (delay) showTimer = window.setTimeout(show, delay);
    else show();
    return;
  }
  window.clearTimeout(showTimer);
  showTimer = undefined;
  if (!visible.value) return;
  // A failed sign-in hands the form and its error back at once.
  const failedSignIn = previous === "signing-in" && !session.isAuthenticated;
  const remaining = hideDelay(previous ?? shown.value ?? "restoring", shownAt, Date.now(), failedSignIn);
  hideTimer = window.setTimeout(() => { hideTimer = undefined; visible.value = false; }, remaining);
});

onBeforeUnmount(clearTimers);
</script>

<template>
  <Teleport to="body">
    <Transition name="auth-transition">
      <div v-if="visible" class="auth-transition" :class="{ dark }" role="status" aria-live="polite">
        <div class="auth-transition-card">
          <OwlMark :size="84" />
          <p class="auth-transition-brand">Sentinel<span>AI</span></p>
          <p class="auth-transition-label">{{ label }}</p>
          <span class="auth-transition-bar" aria-hidden="true"><i></i></span>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
