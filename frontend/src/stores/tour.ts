import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { markSeen, nextStep, previousStep, shouldAutoStart, tourSteps } from "../onboarding/tour";
import { useWorkspaceStore } from "./workspace";

const storage = () => (typeof window === "undefined" ? null : window.localStorage);

/** Shared tour state: the layout auto-starts it once; Ana sayfa can replay it. */
export const useTourStore = defineStore("tour", () => {
  const index = ref<number | null>(null);
  const open = computed(() => index.value !== null);
  const workspace = useWorkspaceStore();
  // Same rule as the sidebar: experiments are listed only for the demo project.
  const steps = computed(() => tourSteps(workspace.current?.is_demo ?? true));
  const total = computed(() => steps.value.length);
  const step = computed(() => (index.value === null ? null : steps.value[index.value] ?? null));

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
    const following = nextStep(index.value, total.value);
    if (following === null) finish();
    else index.value = following;
  }
  function back() { if (index.value !== null) index.value = previousStep(index.value); }

  return { index, open, step, total, start, startIfFirstVisit, finish, next, back };
});
