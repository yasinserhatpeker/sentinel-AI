import { onBeforeUnmount, onMounted, ref } from "vue";
import { useRouter } from "vue-router";

/* Dashboard keyboard shortcuts (spec dashboard-ui-refresh, AC14): "g" then a letter opens a page,
   "?" opens the shortcut list. j/k for lists are handled by the list itself through the
   "dash:list-step" event, so a page decides what moving means. */

export const GO_KEYS: Record<string, string> = {
  o: "/genel-durum", s: "/servisler", i: "/olaylar", n: "/bildirimler",
  e: "/deneyler", k: "/kurulum", a: "/ayarlar", h: "/gecmis",
};
/** Window after "g" in which the second letter counts. */
export const CHORD_MS = 1200;

/** True when a key press belongs to the thing being typed in, or to an open dialog. */
export function typingTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  if (target.closest("dialog[open]")) return true;
  return target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName);
}

export type ShortcutResult = { kind: "go"; path: string } | { kind: "help" } | { kind: "step"; by: 1 | -1 } | { kind: "chord" } | null;

/** What one key press means, given whether "g" was pressed just before. */
export function resolveShortcut(key: string, chordOpen: boolean): ShortcutResult {
  if (chordOpen) return GO_KEYS[key] ? { kind: "go", path: GO_KEYS[key]! } : null;
  if (key === "g") return { kind: "chord" };
  if (key === "?") return { kind: "help" };
  if (key === "j") return { kind: "step", by: 1 };
  if (key === "k") return { kind: "step", by: -1 };
  return null;
}

export function useShortcuts(allowed: (path: string) => boolean) {
  const router = useRouter();
  const helpOpen = ref(false);
  let chordUntil = 0;

  function onKey(event: KeyboardEvent) {
    if (event.metaKey || event.ctrlKey || event.altKey || event.defaultPrevented || typingTarget(event.target)) return;
    const result = resolveShortcut(event.key, Date.now() < chordUntil);
    chordUntil = 0;
    if (!result) return;
    if (result.kind === "chord") { chordUntil = Date.now() + CHORD_MS; return; }
    event.preventDefault();
    if (result.kind === "help") helpOpen.value = true;
    else if (result.kind === "go") { if (allowed(result.path)) void router.push(result.path); }
    else window.dispatchEvent(new CustomEvent("dash:list-step", { detail: result.by }));
  }
  onMounted(() => document.addEventListener("keydown", onKey));
  onBeforeUnmount(() => document.removeEventListener("keydown", onKey));
  return { helpOpen };
}
