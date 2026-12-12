import { nextTick, type Ref } from "vue";

const FOCUSABLE = "button:not([disabled]), a[href], input:not([disabled]), [tabindex='0']";

/**
 * Arrow-key movement for the dashboard's pop-up menus: ↓/↑ move between the items,
 * Home/End jump to the ends, and ↓ on the closed trigger opens the menu on its first item.
 * Tab still walks the items in order, so the keys are a shortcut, not the only path.
 */
export function useMenuKeys(root: Ref<HTMLElement | null>, trigger: Ref<HTMLElement | null>, open: Ref<boolean>, panelSelector = ".dash-menu") {
  const items = () => [...(root.value?.querySelector(panelSelector)?.querySelectorAll<HTMLElement>(FOCUSABLE) ?? [])];

  return function onKeydown(event: KeyboardEvent) {
    if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) return;
    // Text fields keep their own caret keys (the project menu has a name field).
    if (event.target instanceof HTMLInputElement && event.target.type !== "checkbox" && event.target.type !== "radio") return;
    if (!open.value) {
      if (event.target !== trigger.value || event.key !== "ArrowDown") return;
      event.preventDefault();
      open.value = true;
      void nextTick(() => items()[0]?.focus());
      return;
    }
    const list = items();
    if (!list.length) return;
    event.preventDefault();
    const index = list.indexOf(document.activeElement as HTMLElement);
    const last = list.length - 1;
    const next = event.key === "Home" ? 0
      : event.key === "End" ? last
      : event.key === "ArrowDown" ? (index < 0 || index === last ? 0 : index + 1)
      : (index <= 0 ? last : index - 1);
    list[next]!.focus();
  };
}
