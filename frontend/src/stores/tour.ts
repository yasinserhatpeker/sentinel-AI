import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { markSeen, nextStep, previousStep, shouldAutoStart, TOUR_STEP_COUNT, tourSteps } from "../onboarding/tour";

const storage = () => (typeof window === "undefined" ? null : window.localStorage);

/** Shared tour state: the layout auto-starts it once; Ana sayfa can replay it. */
export const useTourStore = defineStore("tour", () => {
  const index = ref<number | null>(null);
  const open = computed(() => index.value !== null);
  const step = computed(() => (index.value === null ? null : tourSteps()[index.value] ?? null));

  function start() { index.value = 0; }
  function startIfFirstVisit(): boolean {
    if (open.value || !shouldAutoStart(storage())) return false;
    start();
    return true;
  }
  function finish() {
    index.value = null;
    markSeen(storage());
  }
  function next() {
    if (index.value === null) return;
    const following = nextStep(index.value);
    if (following === null) finish();
    else index.value = following;
  }
  function back() { if (index.value !== null) index.value = previousStep(index.value); }

  return { index, open, step, total: TOUR_STEP_COUNT, start, startIfFirstVisit, finish, next, back };
});
