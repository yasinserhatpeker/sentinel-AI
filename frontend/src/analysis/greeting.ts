export type Greeting = "Günaydın" | "Tünaydın" | "İyi akşamlar";

/** Greeting by the browser's local hour: 05–11 morning, 12–17 afternoon, otherwise evening. */
export function greetingFor(date: Date): Greeting {
  const hour = date.getHours();
  if (hour >= 5 && hour < 12) return "Günaydın";
  if (hour >= 12 && hour < 18) return "Tünaydın";
  return "İyi akşamlar";
}

type FlagStorage = Pick<Storage, "getItem" | "setItem"> | null;

/** Browser-local UI flag only; no personal data. */
export const MOTION_STORAGE_KEY = "sentinel-dashboard-reduced-motion";

export function readReducedMotion(storage: FlagStorage): boolean {
  try {
    return storage?.getItem(MOTION_STORAGE_KEY) === "1";
  } catch {
    return false;
  }
}

export function writeReducedMotion(storage: FlagStorage, on: boolean): void {
  try {
    storage?.setItem(MOTION_STORAGE_KEY, on ? "1" : "0");
  } catch {
    // Private mode: the choice lasts only for this page.
  }
}
