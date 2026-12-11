<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import BrandMark from "../components/shared/BrandMark.vue";
import { applyDashboardTheme, usePublicPreferences } from "../composables/public-preferences";
import DetectionNotice from "../components/dashboard/DetectionNotice.vue";
import SentinelTour from "../components/dashboard/SentinelTour.vue";
import TopBar from "../components/dashboard/TopBar.vue";
import { useNotificationsStore } from "../stores/notifications";
import { useOverviewStore } from "../stores/overview";
import { useServiceMapStore } from "../stores/service-map";
import { useScopeStore } from "../stores/scope";
import { useSessionStore } from "../stores/session";
import { useTourStore } from "../stores/tour";
import { useWorkspaceStore } from "../stores/workspace";
import { defineCopy } from "../i18n";
import { navLabels, type NavKey } from "../i18n/nav";
import { dashboardHome } from "../router/access";
import { unreadBadge } from "../notifications/labels";

const copy = defineCopy({
  tr: { brand: "SentinelAI, ana sayfaya git", closeMenu: "Menüyü kapat", menu: "Menü", mainMenu: "Ana menü", unread: (count: number) => `${count} okunmamış` },
  en: { brand: "SentinelAI, go to home", closeMenu: "Close menu", menu: "Menu", mainMenu: "Main menu", unread: (count: number) => `${count} unread` },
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

const allNavigationItems: Array<{ nav: NavKey; to: string }> = [
  { nav: "home", to: "/ana-sayfa" },
  { nav: "overview", to: "/genel-durum" },
  { nav: "service", to: "/servisler" },
  { nav: "incidents", to: "/olaylar" },
  { nav: "notifications", to: "/bildirimler" },
  { nav: "experiments", to: "/deneyler" },
  { nav: "setup", to: "/kurulum" },
  { nav: "team", to: "/ekip" },
  { nav: "history", to: "/gecmis" },
  { nav: "settings", to: "/ayarlar" },
];
// Fault experiments run only against the demo stack.
const navigationItems = computed(() => allNavigationItems.filter((item) => {
  if (item.nav === "experiments") return workspace.current?.is_demo ?? true;
  if (item.nav === "team") return workspace.can("member.manage") && !workspace.current?.is_demo;
  if (item.nav === "history") return workspace.can("audit.read");
  return true;
}));
const pageLabel = computed(() => navLabels()[(route.meta.nav as NavKey | undefined) ?? "overview"] ?? navLabels().overview);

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
  // First visit in this browser starts the tour; a sign-in already lands on Ana sayfa.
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
        <BrandMark :size="28" />
        <span>Sentinel<span>AI</span></span>
      </RouterLink>
      <button type="button" class="dash-menu-toggle" aria-controls="dash-navigation" :aria-expanded="navOpen" @click="navOpen = !navOpen">{{ navOpen ? copy().closeMenu : copy().menu }}</button>
      <nav id="dash-navigation" class="dash-nav" :aria-label="copy().mainMenu">
        <RouterLink v-for="item in navigationItems" :key="item.nav" :to="item.to" :data-tour="item.nav" :aria-current="route.meta.nav === item.nav ? 'page' : undefined">
          {{ navLabels()[item.nav] }}
          <span v-if="item.nav === 'notifications' && notifications.unread" class="dash-nav-badge"><span aria-hidden="true">{{ unreadBadge(notifications.unread) }}</span><span class="sr-only">{{ copy().unread(notifications.unread) }}</span></span>
        </RouterLink>
      </nav>
    </aside>
    <main id="dashboard" class="dash-main">
      <h1 class="sr-only">{{ pageLabel }}</h1>
      <TopBar />
      <div class="dash-content page-stage">
        <RouterView v-if="workspace.ready" v-slot="{ Component }">
          <Transition name="page" :duration="{ enter: 320, leave: 120 }">
            <div :key="String(route.meta.nav ?? route.path)" class="page dash-page">
              <component :is="Component" />
            </div>
          </Transition>
        </RouterView>
      </div>
    </main>
    <SentinelTour />
    <DetectionNotice />
  </div>
</template>
