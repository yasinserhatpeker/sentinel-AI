/**
 * The application language. One choice for the public pages and the dashboard, kept in
 * the browser under the same key the public pages always used. Turkish is the default.
 *
 * Copy lives next to the code that shows it, written with `defineCopy({ tr, en })`. The
 * English object must have exactly the Turkish object's shape, so a missing translation
 * fails the typecheck. Helpers outside components read the current language the same way,
 * so computed values and templates follow a switch without a reload.
 */
import { ref, watch } from "vue";

export type Locale = "tr" | "en";

export const LOCALE_KEY = "sentinel-public-locale";

function savedLocale(): Locale {
  try {
    return globalThis.localStorage?.getItem(LOCALE_KEY) === "en" ? "en" : "tr";
  } catch {
    return "tr";
  }
}

export const locale = ref<Locale>(savedLocale());

watch(locale, (value) => {
  try { globalThis.localStorage?.setItem(LOCALE_KEY, value); } catch { /* storage may be blocked */ }
  if (typeof document !== "undefined") document.documentElement.lang = value;
}, { immediate: true });

export function setLocale(value: Locale) {
  locale.value = value;
}

/** Turkish and English copy with the same shape. Call the returned function where it is read. */
export function defineCopy<T>(copy: { tr: T; en: NoInfer<T> }): () => T {
  return () => copy[locale.value];
}

/** The `Intl` locale for dates and numbers. */
export const intlLocale = (): string => (locale.value === "tr" ? "tr-TR" : "en-US");

/** A 0–100 value as a percentage in the reader's language: "%5,5" in Turkish, "5.5%" in English. */
export function formatPercent(value: number, maximumFractionDigits = 1): string {
  return new Intl.NumberFormat(intlLocale(), { style: "percent", maximumFractionDigits }).format(value / 100);
}
