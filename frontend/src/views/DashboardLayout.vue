<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import OwlMark from "../components/shared/OwlMark.vue";
import { applyDashboardTheme, usePublicPreferences } from "../composables/public-preferences";
import DetectionNotice from "../components/dashboard/DetectionNotice.vue";
import SentinelTour from "../components/dashboard/SentinelTour.vue";
import AccountMenu from "../components/dashboard/AccountMenu.vue";
import LanguageSwitch from "../components/dashboard/LanguageSwitch.vue";
import QuickJump from "../components/dashboard/QuickJump.vue";
import NavIcon from "../components/dashboard/NavIcon.vue";
import ProjectMenu from "../components/dashboard/ProjectMenu.vue";
import { useNotificationsStore } from "../stores/notifications";
import { useOverviewStore } from "../stores/overview";
import { useServiceMapStore } from "../stores/service-map";
import { useScopeStore } from "../stores/scope";
import { useSessionStore } from "../stores/session";
import { useTourStore } from "../stores/tour";
import { useWorkspaceStore } from "../stores/workspace";
import { defineCopy } from "../i18n";
import { navLabels, navLines, type NavKey } from "../i18n/nav";
import { dashboardHome } from "../router/access";
import { unreadBadge } from "../notifications/labels";
import { UPGRADE_PATH } from "../workspace/plan";
import { projectName } from "../workspace/project-name";

const copy = defineCopy({
  tr: { brand: "SentinelAI, genel duruma git", closeMenu: "Menüyü kapat", menu: "Menü", mainMenu: "Ana menü", where: "Bulunduğunuz yer", unread: (count: number) => `${count} okunmamış`, upgrade: "Premium'a yükseltin" },
  en: { brand: "SentinelAI, go to overview", closeMenu: "Close menu", menu: "Menu", mainMenu: "Main menu", where: "You are here", unread: (count: number) => `${count} unread`, upgrade: "Upgrade to Premium" },
});

const route = useRoute();
const router = useRouter();
const session = useSessionStore();
const serviceMap = useServiceMapStore();
const scope = useScopeStore();
const overview = useOverviewStore();
const tour = useTourStore();
const workspace = useWorkspaceStore();
const notifications = useNotificationsStore();
const navOpen = ref(false);
const { theme } = usePublicPreferences();
watch(theme, (value) => applyDashboardTheme(document.documentElement, value, true), { immediate: true });

// Two groups (watch, then set up) and the getting-started page last; hairlines, no group labels.
const allNavigationGroups: Array<Array<{ nav: NavKey; to: string }>> = [
  [
    { nav: "overview", to: "/genel-durum" },
    { nav: "service", to: "/servisler" },
    { nav: "incidents", to: "/olaylar" },
    { nav: "notifications", to: "/bildirimler" },
    { nav: "experiments", to: "/deneyler" },
  ],
  [
    { nav: "setup", to: "/kurulum" },
    { nav: "team", to: "/ekip" },
    { nav: "history", to: "/gecmis" },
    { nav: "settings", to: "/ayarlar" },
  ],
  [{ nav: "home", to: "/ana-sayfa" }],
];
// Fault experiments run only against the demo stack.
const navigationGroups = computed(() => allNavigationGroups.map((group) => group.filter((item) => {
  if (item.nav === "experiments") return workspace.current?.is_demo ?? true;
  if (item.nav === "team") return workspace.can("member.manage") && !workspace.current?.is_demo;
  if (item.nav === "history") return workspace.can("audit.read");
  return true;
})).filter((group) => group.length));
const pageNav = computed(() => (route.meta.nav as NavKey | undefined) ?? "overview");
const canSeeSettings = computed(() => navigationGroups.value.some((group) => group.some((item) => item.nav === "settings")));
const settingsLabel = computed(() => navLabels().settings);
const pageLabel = computed(() => navLabels()[pageNav.value] ?? navLabels().overview);
const pageLine = computed(() => navLines()[pageNav.value] ?? "");

watch(() => route.fullPath, () => { navOpen.value = false; });
watch(pageLabel, (label) => {
  document.title = `SentinelAI · ${label}`;
}, { immediate: true });
// An expired session that cannot be refreshed returns to login and back here afterwards.
watch(() => session.isAuthenticated, (authenticated) => {
  if (!authenticated) void router.replace({ path: "/login", query: { next: route.fullPath } });
});

function handleKeydown(event: KeyboardEvent) {
  if (event.key === "Escape") navOpen.value = false;
}

onMounted(() => {
  document.addEventListener("keydown", handleKeydown);
  // Every query needs the workspace's environment, so the workspace loads first.
  void workspace.load().then(() => {
    void scope.loadServices();
    void serviceMap.load();
    if (!overview.data && !overview.loading) void overview.load();
    notifications.start();
  });
  // First visit in this browser starts the tour.
  tour.startIfFirstVisit();
});
onBeforeUnmount(() => {
  document.removeEventListener("keydown", handleKeydown);
  notifications.stop();
  applyDashboardTheme(document.documentElement, theme.value, false);
});
</script>

<template>
  <div class="dash-shell">
    <aside class="dash-sidebar" :class="{ 'dash-sidebar--closed': !navOpen }">
      <RouterLink class="dash-brand" :to="dashboardHome" :aria-label="copy().brand">
        <OwlMark :size="26" />
        <span>Sentinel<span>AI</span></span>
      </RouterLink>
      <button type="button" class="dash-menu-toggle" aria-controls="dash-navigation" :aria-expanded="navOpen" @click="navOpen = !navOpen">{{ navOpen ? copy().closeMenu : copy().menu }}</button>
      <ProjectMenu />
      <nav id="dash-navigation" class="dash-nav" :aria-label="copy().mainMenu">
        <div v-for="(group, index) in navigationGroups" :key="index" class="dash-nav-group">
          <RouterLink v-for="item in group" :key="item.nav" :to="item.to" :data-tour="item.nav" :aria-current="route.meta.nav === item.nav ? 'page' : undefined">
            <NavIcon :name="item.nav" />
            {{ navLabels()[item.nav] }}
            <span v-if="item.nav === 'notifications' && notifications.unread" class="dash-nav-badge"><span aria-hidden="true">{{ unreadBadge(notifications.unread) }}</span><span class="sr-only">{{ copy().unread(notifications.unread) }}</span></span>
          </RouterLink>
        </div>
      </nav>
      <div v-if="workspace.canUpgrade" class="dash-sidebar-foot">
        <RouterLink :to="UPGRADE_PATH" class="dash-btn dash-btn--secondary dash-btn--sm"><NavIcon name="upgrade" />{{ copy().upgrade }}</RouterLink>
      </div>
    </aside>
    <main id="dashboard" class="dash-main">
      <header class="dash-topbar">
        <nav class="dash-crumbs" :aria-label="copy().where">
          <span v-if="workspace.current">{{ projectName(workspace.current) }}</span>
          <svg v-if="workspace.current" viewBox="0 0 16 16" width="12" height="12" aria-hidden="true"><path d="M6 4l4 4-4 4" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" /></svg>
          <span aria-current="page">{{ pageLabel }}</span>
        </nav>
        <QuickJump :pages="navigationGroups.flat()" />
        <div class="dash-topbar-tools">
          <LanguageSwitch />
          <RouterLink v-if="canSeeSettings" class="dash-icon-btn" to="/ayarlar" :aria-label="settingsLabel" :title="settingsLabel"><NavIcon name="settings" /></RouterLink>
          <span class="dash-topbar-sep" aria-hidden="true"></span>
          <AccountMenu :can-see-settings="canSeeSettings" />
        </div>
      </header>
      <div class="dash-body">
      <header class="dash-head">
        <div class="dash-head-text">
          <h1>{{ pageLabel }}</h1>
          <p v-if="pageLine">{{ pageLine }}</p>
        </div>
        <div class="dash-head-tools">
          <div id="dash-head-actions" class="dash-head-actions"></div>
        </div>
      </header>
      <div class="dash-content page-stage">
        <RouterView v-if="workspace.ready" v-slot="{ Component }">
          <Transition name="page" :duration="{ enter: 320, leave: 120 }">
            <div :key="String(route.meta.nav ?? route.path)" class="page dash-page">
              <component :is="Component" />
            </div>
          </Transition>
        </RouterView>
      </div>
      </div>
    </main>
    <SentinelTour />
    <DetectionNotice />
  </div>
</template>
