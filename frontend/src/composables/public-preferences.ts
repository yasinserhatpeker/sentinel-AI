import { ref, watch, type Ref } from "vue";

export type PublicLocale = "tr" | "en";
export type PublicTheme = "light" | "dark";
export type PublicPage = "landing" | "contact" | "login" | "signup";

/** A saved choice wins; otherwise the first visit follows the operating system theme. */
export function initialTheme(saved: string | null, prefersDark: boolean): PublicTheme {
  return saved === "dark" || saved === "light" ? saved : prefersDark ? "dark" : "light";
}

/**
 * The dashboard shares the public theme choice. While it is mounted the class sits on
 * `<html>`, so teleported surfaces (tour, dialogs, auth screen) follow it too.
 */
export function applyDashboardTheme(root: { classList: DOMTokenList }, theme: PublicTheme, mounted: boolean) {
  root.classList.toggle("dark", mounted && theme === "dark");
}

let preferences: { locale: Ref<PublicLocale>; theme: Ref<PublicTheme>; toggleTheme: () => void } | null = null;

/** Locale and theme shared by the public pages and the dashboard; created once, on first use. */
export function usePublicPreferences() {
  if (preferences) return preferences;
  const locale = ref<PublicLocale>(window.localStorage.getItem("sentinel-public-locale") === "en" ? "en" : "tr");
  const theme = ref<PublicTheme>(initialTheme(window.localStorage.getItem("sentinel-public-theme"), window.matchMedia("(prefers-color-scheme: dark)").matches));
  watch(theme, (value, previous) => { if (previous !== undefined) window.localStorage.setItem("sentinel-public-theme", value); document.querySelector('meta[name="theme-color"]')?.setAttribute("content", value === "dark" ? "#0b1422" : "#f8fafc"); }, { immediate: true });
  watch(locale, (value) => { window.localStorage.setItem("sentinel-public-locale", value); });
  preferences = { locale, theme, toggleTheme: () => { theme.value = theme.value === "light" ? "dark" : "light"; } };
  return preferences;
}

export function setPublicMetadata(page: PublicPage, value: PublicLocale) {
  document.documentElement.lang = value;
  document.title = page === "signup"
    ? value === "tr" ? "SentinelAI · Ücretsiz hesap" : "SentinelAI · Free account"
    : page === "contact"
    ? value === "tr" ? "SentinelAI · Erişim talebi" : "SentinelAI · Request access"
    : value === "tr" ? "SentinelAI · Servisleri izleyin, olayları inceleyin" : "SentinelAI · Monitor services, investigate incidents";
}
