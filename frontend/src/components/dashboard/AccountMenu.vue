<script setup lang="ts">
import { projectName } from "../../workspace/project-name";
import { usePeopleStore } from "../../stores/people";
import { useMenuKeys } from "../../composables/menu-keys";
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { useExclusiveMenu } from "../../composables/exclusive-menu";
import { defineCopy } from "../../i18n";
import { usePreferencesStore } from "../../stores/preferences";
import { useScopeStore } from "../../stores/scope";
import { useSessionStore } from "../../stores/session";
import { useTourStore } from "../../stores/tour";
import { useWorkspaceStore } from "../../stores/workspace";

/* Account menu at the right of the top bar (spec dashboard-ui-refresh): who is signed in, settings,
   motion, the tour and the guide, and sign-out. Language and theme sit next to it in the top bar. */
const copy = defineCopy({
  tr: {
    developer: "Geliştirici", owner: "Proje sahibi", operator: "Operatör",
    account: "Hesap menüsü", profile: "Profil", settings: "Ayarlar", motion: "Hareketi azalt",
    tour: "Turu başlat", guide: "Başlarken", keys: "Klavye kısayolları", signOut: "Çıkış yap",
  },
  en: {
    developer: "Developer", owner: "Project owner", operator: "Operator",
    account: "Account menu", profile: "Profile", settings: "Settings", motion: "Reduce motion",
    tour: "Start the tour", guide: "Get started", keys: "Keyboard shortcuts", signOut: "Sign out",
  },
});

const route = useRoute();
const router = useRouter();
const session = useSessionStore();
const scope = useScopeStore();
const tour = useTourStore();
const preferences = usePreferencesStore();
const workspace = useWorkspaceStore();

// The profile name once it is loaded; the sign-in name until then.
const people = usePeopleStore();
const displayName = computed(() => people.profile?.name || session.username);
const roleLabel = computed(() => {
  if (session.role === "developer") return copy().developer;
  return workspace.current?.role === "owner" ? copy().owner : copy().operator;
});
defineProps<{ canSeeSettings?: boolean }>();
const emit = defineEmits<{ shortcuts: [] }>();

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
      <span class="account-avatar" aria-hidden="true"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z" /><path d="M4.5 20.5c1.2-3.7 4.2-5.5 7.5-5.5s6.3 1.8 7.5 5.5" /></svg></span>
      <span class="account-name" aria-hidden="true"><strong>{{ displayName }}</strong><small>{{ roleLabel }}</small></span>
      <svg class="account-chevron" viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" /></svg>
    </button>
    <div v-if="open" id="account-menu" class="account-menu dash-menu">
      <div class="account-who"><strong>{{ displayName }}</strong><span>{{ roleLabel }}<template v-if="workspace.current"> · {{ projectName(workspace.current) }}</template></span></div>
      <RouterLink class="dash-menu-item" to="/profil" @click="close()">{{ copy().profile }}</RouterLink>
      <RouterLink v-if="canSeeSettings" class="dash-menu-item" to="/ayarlar" @click="close()">{{ copy().settings }}</RouterLink>
      <div v-if="canSeeSettings" class="dash-menu-sep" role="separator"></div>
      <button type="button" class="dash-menu-item" role="switch" :aria-checked="preferences.reducedMotion" @click="preferences.toggleReducedMotion()">
        <span>{{ copy().motion }}</span><i class="account-switch" aria-hidden="true"></i>
      </button>
      <div class="dash-menu-sep" role="separator"></div>
      <button type="button" class="dash-menu-item" @click="startTour">{{ copy().tour }}</button>
      <button type="button" class="dash-menu-item" @click="openGuide">{{ copy().guide }}</button>
      <button type="button" class="dash-menu-item" @click="close(); emit('shortcuts')">{{ copy().keys }}<kbd class="account-kbd" aria-hidden="true">?</kbd></button>
      <div class="dash-menu-sep" role="separator"></div>
      <button type="button" class="dash-menu-item account-signout" @click="signOut">{{ copy().signOut }}</button>
    </div>
  </div>
</template>

<style scoped>
.account { position: relative; flex: none; }
.account-trigger { display: flex; min-height: 38px; align-items: center; gap: 9px; padding: 3px 8px 3px 3px; border: 1px solid transparent; border-radius: var(--radius-md); background: transparent; color: var(--color-heading); font: inherit; text-align: left; cursor: pointer; }
.account-avatar { display: grid; width: 30px; height: 30px; flex: none; place-items: center; border-radius: 50%; background: var(--tint-blue-bg); color: var(--tint-blue-ink); font-size: var(--text-xs); font-weight: 600; }
.account-name { display: grid; min-width: 0; max-width: 160px; line-height: 1.25; }
.account-name strong { overflow: hidden; font-size: var(--text-sm); font-weight: 600; text-overflow: ellipsis; white-space: nowrap; }
.account-name small { overflow: hidden; color: var(--color-muted); font-size: var(--text-xs); text-overflow: ellipsis; white-space: nowrap; }
.account-chevron { flex: none; color: var(--color-muted); }
@media (max-width: 820px) { .account-name, .account-chevron { display: none; } .account-trigger { padding: 3px; } }
.account-trigger[aria-expanded="true"] { border-color: var(--color-line); background: var(--color-surface-alt); }
@media (hover: hover) { .account-trigger:hover { background: var(--color-surface-alt); } }
.account-menu { top: calc(100% + 8px); right: 0; width: 248px; animation: dash-pop 160ms ease-out; }
.account-who { display: grid; gap: 2px; margin-bottom: 4px; padding: 8px 10px 10px; border-bottom: 1px solid var(--color-line); }
.account-who strong { overflow: hidden; color: var(--color-heading); font-size: var(--text-base); text-overflow: ellipsis; white-space: nowrap; }
.account-who span { color: var(--color-muted); font-size: var(--text-sm); }
.account-switch { position: relative; width: 30px; height: 18px; flex: none; border-radius: var(--radius-md); background: var(--color-line); }
.account-switch::after { content: ""; position: absolute; top: 2px; left: 2px; width: 14px; height: 14px; border-radius: 50%; background: #fff; box-shadow: 0 1px 2px rgba(0, 0, 0, .25); transition: transform 150ms ease; }
[aria-checked="true"] > .account-switch { background: var(--tint-blue-mark); }
[aria-checked="true"] > .account-switch::after { transform: translateX(12px); }
.account-kbd { padding: 0 6px; border: 1px solid var(--color-line); border-radius: var(--radius-sm); color: var(--color-muted); font: inherit; font-size: var(--text-xs); }
.account-signout { color: var(--tint-red-ink); }
</style>
