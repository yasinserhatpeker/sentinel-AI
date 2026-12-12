<script setup lang="ts">
import { useMenuKeys } from "../../composables/menu-keys";
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { useExclusiveMenu } from "../../composables/exclusive-menu";
import { usePublicPreferences } from "../../composables/public-preferences";
import { defineCopy, locale, setLocale } from "../../i18n";
import { usePreferencesStore } from "../../stores/preferences";
import { useScopeStore } from "../../stores/scope";
import { useSessionStore } from "../../stores/session";
import { useTourStore } from "../../stores/tour";
import { useWorkspaceStore } from "../../stores/workspace";

/* Account menu at the top right (spec dashboard-ui-refresh): who is signed in, theme, language,
   motion, the tour and the guide, and sign-out. Replaces the old top bar's separate buttons. */
const copy = defineCopy({
  tr: {
    developer: "Geliştirici", owner: "Proje sahibi", operator: "Operatör",
    account: "Hesap menüsü", theme: "Koyu tema", motion: "Hareketi azalt", language: "Dil",
    tour: "Turu başlat", guide: "Başlarken", signOut: "Çıkış yap",
  },
  en: {
    developer: "Developer", owner: "Project owner", operator: "Operator",
    account: "Account menu", theme: "Dark theme", motion: "Reduce motion", language: "Language",
    tour: "Start the tour", guide: "Get started", signOut: "Sign out",
  },
});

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
const initials = computed(() => (session.username ?? "").replace(/[^\p{L}\p{N}]/gu, "").slice(0, 2).toUpperCase() || "·");

const open = ref(false);
useExclusiveMenu(open);
const root = ref<HTMLElement | null>(null);
const trigger = ref<HTMLButtonElement | null>(null);
const menuKeys = useMenuKeys(root, trigger, open);

function close(returnFocus = false) {
  const was = open.value;
  open.value = false;
  if (returnFocus && was) void nextTick(() => trigger.value?.focus());
}
function handleOutside(event: PointerEvent) {
  if (open.value && event.target instanceof Node && !root.value?.contains(event.target)) close();
}
function handleKeydown(event: KeyboardEvent) {
  if (event.key === "Escape" && open.value) close(true);
}
function startTour() { close(); tour.start(); }
function openGuide() { close(); void router.push("/ana-sayfa"); }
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
  <div ref="root" class="account" @keydown="menuKeys">
    <button ref="trigger" type="button" class="account-trigger" :aria-label="copy().account" aria-haspopup="true" aria-controls="account-menu" :aria-expanded="open" @click="open = !open">
      <span aria-hidden="true">{{ initials }}</span>
    </button>
    <div v-if="open" id="account-menu" class="account-menu dash-menu">
      <div class="account-who"><strong>{{ session.username }}</strong><span>{{ roleLabel }}</span></div>
      <button type="button" class="dash-menu-item" role="switch" :aria-checked="theme === 'dark'" @click="toggleTheme">
        <span>{{ copy().theme }}</span><i class="account-switch" aria-hidden="true"></i>
      </button>
      <button type="button" class="dash-menu-item" role="switch" :aria-checked="preferences.reducedMotion" @click="preferences.toggleReducedMotion()">
        <span>{{ copy().motion }}</span><i class="account-switch" aria-hidden="true"></i>
      </button>
      <div class="dash-menu-item account-language" role="group" :aria-label="copy().language">
        <span>{{ copy().language }}</span>
        <span class="account-langs">
          <button type="button" :aria-pressed="locale === 'tr'" @click="setLocale('tr')">TR</button>
          <button type="button" :aria-pressed="locale === 'en'" @click="setLocale('en')">EN</button>
        </span>
      </div>
      <div class="dash-menu-sep" role="separator"></div>
      <button type="button" class="dash-menu-item" @click="startTour">{{ copy().tour }}</button>
      <button type="button" class="dash-menu-item" @click="openGuide">{{ copy().guide }}</button>
      <div class="dash-menu-sep" role="separator"></div>
      <button type="button" class="dash-menu-item account-signout" @click="signOut">{{ copy().signOut }}</button>
    </div>
  </div>
</template>

<style scoped>
.account { position: relative; flex: none; }
.account-trigger { display: grid; width: 34px; height: 34px; place-items: center; padding: 0; border: 1px solid var(--color-line); border-radius: 50%; background: var(--tint-blue-bg); color: var(--tint-blue-ink); font: inherit; font-size: var(--text-xs); font-weight: 650; cursor: pointer; }
.account-trigger[aria-expanded="true"] { border-color: var(--tint-blue-mark); }
@media (hover: hover) { .account-trigger:hover { border-color: var(--tint-blue-mark); } }
.account-menu { top: calc(100% + 8px); right: 0; width: 248px; animation: dash-pop 160ms ease-out; }
.account-who { display: grid; gap: 2px; margin-bottom: 4px; padding: 8px 10px 10px; border-bottom: 1px solid var(--color-line); }
.account-who strong { overflow: hidden; color: var(--color-heading); font-size: var(--text-base); text-overflow: ellipsis; white-space: nowrap; }
.account-who span { color: var(--color-muted); font-size: var(--text-sm); }
.account-switch { position: relative; width: 30px; height: 18px; flex: none; border-radius: var(--radius-md); background: var(--color-line); }
.account-switch::after { content: ""; position: absolute; top: 2px; left: 2px; width: 14px; height: 14px; border-radius: 50%; background: #fff; box-shadow: 0 1px 2px rgba(0, 0, 0, .25); transition: transform 150ms ease; }
[aria-checked="true"] > .account-switch { background: var(--tint-blue-mark); }
[aria-checked="true"] > .account-switch::after { transform: translateX(12px); }
.account-language { cursor: default; }
@media (hover: hover) { .account-language:hover { background: transparent; } }
.account-langs { display: inline-flex; gap: 2px; padding: 2px; border: 1px solid var(--color-line); border-radius: var(--radius-md); }
.account-langs button { min-width: 32px; min-height: 22px; padding: 0 6px; border: 0; border-radius: var(--radius-sm); background: transparent; color: var(--color-muted); font: inherit; font-size: var(--text-xs); font-weight: 600; cursor: pointer; }
.account-langs button[aria-pressed="true"] { background: var(--tint-blue-bg); color: var(--tint-blue-ink); }
.account-signout { color: var(--tint-red-ink); }
</style>
