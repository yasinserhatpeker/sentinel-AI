import { ref, watch, type Ref, type WritableComputedRef } from "vue";

const active = ref<symbol | null>(null);

/**
 * Only one popup menu is open at a time: opening one closes any other that uses this
 * composable (project, language, settings and account menus in the top bar).
 */
export function useExclusiveMenu(open: Ref<boolean> | WritableComputedRef<boolean>): void {
  const id = Symbol("menu");
  watch(open, (value) => {
    if (value) active.value = id;
    else if (active.value === id) active.value = null;
  });
  watch(active, (value) => {
    if (value !== id && open.value) open.value = false;
  });
}
