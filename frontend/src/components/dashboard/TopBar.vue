<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { usePublicPreferences } from "../../composables/public-preferences";
import { usePreferencesStore } from "../../stores/preferences";
import { useScopeStore } from "../../stores/scope";
import { useSessionStore } from "../../stores/session";
import { useTourStore } from "../../stores/tour";
import { useWorkspaceStore } from "../../stores/workspace";
import { UPGRADE_PATH } from "../../workspace/plan";
import ProjectMenu from "./ProjectMenu.vue";
import { defineCopy, locale, setLocale, type Locale } from "../../i18n";

const copy = defineCopy({
  tr: {
    developer: "Geliştirici", owner: "Proje sahibi", operator: "Operatör",
    upgrade: "Premium'a yükseltin", dark: "Koyu temaya geç", light: "Açık temaya geç",
    settings: "Ayarlar", tour: "Turu başlat", motion: "Hareketi azalt", language: "Dil",
    account: "Hesap menüsü", guide: "Kullanım rehberi", setup: "Kurulum ve plan", signOut: "Çıkış yap",
  },
  en: {
    developer: "Developer", owner: "Project owner", operator: "Operator",
    upgrade: "Upgrade to Premium", dark: "Switch to dark theme", light: "Switch to light theme",
    settings: "Settings", tour: "Start the tour", motion: "Reduce motion", language: "Language",
    account: "Account menu", guide: "User guide", setup: "Setup and plan", signOut: "Sign out",
  },
});
// Language names are written in their own language, so each is findable in either mode.
const languages: Array<{ value: Locale; label: string }> = [{ value: "tr", label: "Türkçe" }, { value: "en", label: "English" }];

type MenuName = "settings" | "account";

const route = useRoute();
const router = useRouter();
const session = useSessionStore();
const scope = useScopeStore();
const tour = useTourStore();
const preferences = usePreferencesStore();
const workspace = useWorkspaceStore();
const { theme, toggleTheme } = usePublicPreferences();

const roleLabel = computed(() => {
  if (session.role === "developer") return copy().developer;
  return workspace.current?.role === "owner" ? copy().owner : copy().operator;
});

const openMenu = ref<MenuName | null>(null);
const root = ref<HTMLElement | null>(null);
const settingsButton = ref<HTMLButtonElement | null>(null);
const accountButton = ref<HTMLButtonElement | null>(null);

function toggle(name: MenuName) { openMenu.value = openMenu.value === name ? null : name; }
function close(returnFocus = false) {
  const was = openMenu.value;
  openMenu.value = null;
  if (returnFocus && was) void nextTick(() => (was === "settings" ? settingsButton : accountButton).value?.focus());
}
function handleOutside(event: PointerEvent) {
  if (openMenu.value && event.target instanceof Node && !root.value?.contains(event.target)) close();
}
function handleKeydown(event: KeyboardEvent) {
  if (event.key === "Escape" && openMenu.value) close(true);
}

function startTour() { close(); tour.start(); }
function openGuide() { close(); void router.push("/ana-sayfa"); }
function openSetup() { close(); void router.push("/kurulum"); }
async function signOut() {
  close();
  await session.signOut().catch(() => undefined);
  scope.reset();
  workspace.reset();
  await router.replace("/");
}

watch(() => route.fullPath, () => close());
onMounted(() => {
  document.addEventListener("pointerdown", handleOutside);
  document.addEventListener("keydown", handleKeydown);
});
onBeforeUnmount(() => {
  document.removeEventListener("pointerdown", handleOutside);
  document.removeEventListener("keydown", handleKeydown);
});
</script>

<template>
  <header ref="root" class="top-bar">
    <ProjectMenu />
    <div class="top-bar-actions">
      <RouterLink v-if="workspace.canUpgrade" :to="UPGRADE_PATH" class="top-bar-upgrade" :title="copy().upgrade">
        <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M5 12l7-7 7 7" /></svg>
        <span>{{ copy().upgrade }}</span>
      </RouterLink>
      <button type="button" class="top-bar-icon top-bar-theme" :aria-label="theme === 'light' ? copy().dark : copy().light" :aria-pressed="theme === 'dark'" @click="toggleTheme">
        <svg v-if="theme === 'light'" viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20.5 13.1A8.5 8.5 0 0 1 10.9 3.5 8.5 8.5 0 1 0 20.5 13.1Z" /></svg>
        <svg v-else viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="4" /><path d="M12 2v2m0 16v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42" /></svg>
      </button>
      <div class="top-bar-item">
        <button ref="settingsButton" type="button" class="top-bar-icon" :aria-label="copy().settings" aria-haspopup="true" aria-controls="top-bar-settings" :aria-expanded="openMenu === 'settings'" @click="toggle('settings')">
          <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="3" />
            <path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" />
          </svg>
        </button>
        <div v-if="openMenu === 'settings'" id="top-bar-settings" class="top-bar-menu">
          <p class="top-bar-menu-head">{{ copy().settings }}</p>
          <button type="button" @click="startTour">{{ copy().tour }}</button>
          <button type="button" class="top-bar-switch" role="switch" :aria-checked="preferences.reducedMotion" @click="preferences.toggleReducedMotion()">
            <span>{{ copy().motion }}</span>
            <i aria-hidden="true"></i>
          </button>
          <p id="top-bar-language" class="top-bar-menu-head top-bar-menu-sub">{{ copy().language }}</p>
          <div role="radiogroup" aria-labelledby="top-bar-language">
            <button v-for="item in languages" :key="item.value" type="button" role="radio" :lang="item.value" :aria-checked="locale === item.value" @click="setLocale(item.value)">
              <span>{{ item.label }}</span>
              <svg v-if="locale === item.value" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>
            </button>
          </div>
        </div>
      </div>
      <div class="top-bar-item">
        <button ref="accountButton" type="button" class="top-bar-icon top-bar-avatar" :aria-label="copy().account" aria-haspopup="true" aria-controls="top-bar-account" :aria-expanded="openMenu === 'account'" @click="toggle('account')">
          <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="8" r="4" />
            <path d="M4 20.5c1.4-3.6 4.4-5.5 8-5.5s6.6 1.9 8 5.5" />
          </svg>
        </button>
        <div v-if="openMenu === 'account'" id="top-bar-account" class="top-bar-menu">
          <div class="top-bar-who"><strong>{{ session.username }}</strong><span>{{ roleLabel }}</span></div>
          <button type="button" @click="openGuide">{{ copy().guide }}</button>
          <button type="button" @click="openSetup">{{ copy().setup }}</button>
        </div>
      </div>
      <button type="button" class="top-bar-signout" :title="copy().signOut" @click="signOut">
        <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
          <path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3" />
          <path d="M10 16l-4-4 4-4" />
          <path d="M6 12h10" />
        </svg>
        <span>{{ copy().signOut }}</span>
      </button>
    </div>
  </header>
</template>

<style scoped>
/* The bar is a size container: labels collapse to icons by its own width, and a last item wraps instead of leaving the screen. */
.top-bar { container-type: inline-size; display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 12px 16px; width: 100%; max-width: 1200px; margin-bottom: 28px; padding-bottom: 18px; border-bottom: 1px solid var(--color-line); }
.top-bar-actions { display: flex; flex-wrap: wrap; min-width: 0; align-items: center; justify-content: flex-end; gap: 10px; }
.top-bar-upgrade { display: inline-flex; min-height: 40px; align-items: center; gap: 8px; padding: 0 14px; border-radius: 10px; background: var(--color-primary); color: var(--color-on-primary); font-size: 14px; font-weight: 650; text-decoration: none; white-space: nowrap; transition: background-color 170ms ease; }
.top-bar-upgrade:hover { background: var(--color-primary-hover); }
.top-bar-upgrade:focus-visible { outline: 3px solid var(--color-focus); outline-offset: 2px; }
.top-bar-item { position: relative; }
.top-bar-icon { display: grid; width: 40px; height: 40px; place-items: center; padding: 0; border: 1px solid var(--color-line); border-radius: 50%; background: var(--color-card); color: var(--color-heading); cursor: pointer; transition: background-color 170ms ease, border-color 170ms ease, transform 190ms ease, box-shadow 190ms ease; }
.top-bar-icon:hover, .top-bar-icon[aria-expanded="true"] { border-color: var(--color-control-line); background: var(--color-surface-alt); transform: translateY(-1px); box-shadow: 0 6px 14px rgba(22, 36, 53, .1); }
.top-bar-icon[aria-controls="top-bar-settings"]:hover svg { transform: rotate(40deg); }
.top-bar-icon svg { transition: transform 320ms cubic-bezier(.2, .7, .2, 1); }
.top-bar-theme:hover svg { transform: rotate(-18deg); }
.top-bar-theme { flex: none; }
.top-bar-item, .top-bar-signout { flex: none; }
.top-bar-avatar { background: var(--color-sentinel-surface); }
.top-bar-signout { display: inline-flex; height: 40px; align-items: center; gap: 8px; padding: 0 16px 0 14px; border: 1px solid var(--color-line); border-radius: 20px; background: var(--color-card); color: var(--color-heading); font: inherit; font-size: 14px; font-weight: 600; cursor: pointer; transition: background-color 170ms ease, border-color 170ms ease, transform 190ms ease, box-shadow 190ms ease; }
.top-bar-signout:hover { border-color: var(--color-control-line); background: var(--color-surface-alt); transform: translateY(-1px); box-shadow: 0 6px 14px rgba(22, 36, 53, .1); }
.top-bar-signout:hover svg { transform: translateX(-2px); }
.top-bar-signout svg { transition: transform 200ms ease; }
.top-bar-menu { position: absolute; z-index: 60; top: calc(100% + 8px); right: 0; width: 230px; padding: 6px; border: 1px solid var(--color-line); border-radius: 12px; background: var(--color-card); box-shadow: 0 14px 30px rgba(22, 36, 53, .16); animation: dash-pop 180ms cubic-bezier(.2, .8, .2, 1); }
.top-bar-menu-head { margin: 6px 10px 8px; color: var(--color-muted); font-size: 12px; font-weight: 700; letter-spacing: .04em; text-transform: uppercase; }
.top-bar-menu-sub { margin-top: 12px; padding-top: 10px; border-top: 1px solid var(--color-line); }
.top-bar-who { display: grid; gap: 2px; margin-bottom: 4px; padding: 8px 10px 12px; border-bottom: 1px solid var(--color-line); font-size: 14px; }
.top-bar-who strong { overflow: hidden; color: var(--color-ink); text-overflow: ellipsis; white-space: nowrap; }
.top-bar-who span { color: var(--color-muted); font-size: 13px; }
.top-bar-menu button { display: flex; width: 100%; min-height: 40px; align-items: center; justify-content: space-between; gap: 10px; padding: 0 10px; border: 0; border-radius: 7px; background: transparent; color: var(--color-ink); font-size: 14px; font-weight: 600; text-align: left; cursor: pointer; }
.top-bar-menu button:hover { background: var(--color-surface-alt); }
.top-bar-switch i { position: relative; width: 34px; height: 20px; flex: none; border-radius: 10px; background: var(--color-line); transition: background-color 170ms ease; }
.top-bar-switch i::after { content: ""; position: absolute; top: 2px; left: 2px; width: 16px; height: 16px; border-radius: 50%; background: #fff; box-shadow: 0 1px 3px rgba(0, 0, 0, .2); transition: transform 170ms ease; }
.top-bar-switch[aria-checked="true"] i { background: var(--color-switch-on); }
.top-bar-switch[aria-checked="true"] i::after { transform: translateX(14px); }
@media (max-width: 560px) {
  .top-bar { margin-bottom: 20px; padding-bottom: 14px; }
}
/* Labels give way in order of need: sign-out first, the upgrade offer last. */
@container (max-width: 820px) {
  .top-bar-signout { width: 40px; padding: 0; justify-content: center; }
  .top-bar-signout span { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
}
@container (max-width: 640px) {
  .top-bar-upgrade { width: 40px; padding: 0; justify-content: center; }
  .top-bar-upgrade span { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
}
</style>
