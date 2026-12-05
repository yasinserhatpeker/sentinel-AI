import { defineStore } from "pinia";
import { ref } from "vue";

export type ToastVariant = "success" | "error" | "info";

export interface ToastAction { label: string; run: () => void }

export interface Toast {
  id: number;
  variant: ToastVariant;
  message: string;
  action?: ToastAction;
  durationMs: number;
  paused: boolean;
}

export interface ToastOptions { variant?: ToastVariant; message: string; action?: ToastAction; durationMs?: number }

export const TOAST_LIMIT = 3;
const FLASH_KEY = "sentinel-toast";
export const TOAST_DURATION_MS: Record<ToastVariant, number> = { success: 5000, info: 5000, error: 8000 };

/** Short-lived results of the user's own actions. Persistent states stay on the page. */
export const useToastStore = defineStore("toast", () => {
  const items = ref<Toast[]>([]);
  const timers = new Map<number, { handle: number; startedAt: number; remainingMs: number }>();
  let nextId = 1;

  function clearTimer(id: number) {
    const timer = timers.get(id);
    if (timer) window.clearTimeout(timer.handle);
    timers.delete(id);
  }

  function startTimer(id: number, remainingMs: number) {
    clearTimer(id);
    const handle = window.setTimeout(() => dismiss(id), remainingMs);
    timers.set(id, { handle, startedAt: Date.now(), remainingMs });
  }

  function dismiss(id: number) {
    clearTimer(id);
    items.value = items.value.filter((item) => item.id !== id);
  }

  function show({ variant = "info", message, action, durationMs }: ToastOptions): number {
    // Repeating the newest message restarts it instead of stacking a copy.
    const top = items.value[0];
    if (top && top.message === message && top.variant === variant && !action && !top.action) {
      startTimer(top.id, top.durationMs);
      return top.id;
    }
    const toast: Toast = { id: nextId++, variant, message, action, durationMs: durationMs ?? TOAST_DURATION_MS[variant], paused: false };
    items.value = [toast, ...items.value];
    for (const dropped of items.value.slice(TOAST_LIMIT)) clearTimer(dropped.id);
    items.value = items.value.slice(0, TOAST_LIMIT);
    startTimer(toast.id, toast.durationMs);
    return toast.id;
  }

  /** Hovering or focusing a toast stops its clock; leaving it continues from where it stopped. */
  function pause(id: number) {
    const timer = timers.get(id);
    const toast = items.value.find((item) => item.id === id);
    if (!timer || !toast || toast.paused) return;
    window.clearTimeout(timer.handle);
    timer.remainingMs = Math.max(0, timer.remainingMs - (Date.now() - timer.startedAt));
    toast.paused = true;
  }

  function resume(id: number) {
    const timer = timers.get(id);
    const toast = items.value.find((item) => item.id === id);
    if (!timer || !toast || !toast.paused) return;
    toast.paused = false;
    startTimer(id, timer.remainingMs);
  }

  function runAction(id: number) {
    const toast = items.value.find((item) => item.id === id);
    dismiss(id);
    toast?.action?.run();
  }

  function clear() {
    for (const id of [...timers.keys()]) clearTimer(id);
    items.value = [];
  }

  /** For a result that is followed by a full page load: shown once the next page starts. */
  function flash(options: ToastOptions) {
    try {
      window.sessionStorage.setItem(FLASH_KEY, JSON.stringify({ variant: options.variant, message: options.message }));
    } catch {
      // Private mode without storage: the result is simply not repeated after the reload.
    }
  }

  function consumeFlash() {
    try {
      const raw = window.sessionStorage.getItem(FLASH_KEY);
      window.sessionStorage.removeItem(FLASH_KEY);
      if (!raw) return;
      const saved = JSON.parse(raw) as Partial<ToastOptions>;
      if (typeof saved.message === "string" && saved.message) show({ variant: saved.variant, message: saved.message.slice(0, 200) });
    } catch {
      // A malformed entry is dropped.
    }
  }

  const success = (message: string, options: Omit<ToastOptions, "message" | "variant"> = {}) => show({ ...options, message, variant: "success" });
  const error = (message: string, options: Omit<ToastOptions, "message" | "variant"> = {}) => show({ ...options, message, variant: "error" });
  const info = (message: string, options: Omit<ToastOptions, "message" | "variant"> = {}) => show({ ...options, message, variant: "info" });

  return { items, show, success, error, info, dismiss, pause, resume, runAction, clear, flash, consumeFlash };
});
