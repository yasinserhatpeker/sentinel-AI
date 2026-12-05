<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import OwlMark from "../components/shared/OwlMark.vue";
import { applyDashboardTheme, usePublicPreferences } from "../composables/public-preferences";
import DetectionNotice from "../components/dashboard/DetectionNotice.vue";
import SentinelTour from "../components/dashboard/SentinelTour.vue";
import TopBar from "../components/dashboard/TopBar.vue";
import { useOverviewStore } from "../stores/overview";
import { useScopeStore } from "../stores/scope";
import { useSessionStore } from "../stores/session";
import { useTourStore } from "../stores/tour";
import { useWorkspaceStore } from "../stores/workspace";

const route = useRoute();
const router = useRouter();
const session = useSessionStore();
const scope = useScopeStore();
const overview = useOverviewStore();
const tour = useTourStore();
const workspace = useWorkspaceStore();
const navOpen = ref(false);
const { theme } = usePublicPreferences();
watch(theme, (value) => applyDashboardTheme(document.documentElement, value, true), { immediate: true });

const allNavigationItems = [
  { nav: "home", label: "Ana sayfa", to: "/ana-sayfa" },
  { nav: "overview", label: "Genel durum", to: "/genel-durum" },
  { nav: "service", label: "Servisler", to: "/servisler" },
  { nav: "incidents", label: "Olaylar", to: "/olaylar" },
  { nav: "experiments", label: "Deneyler", to: "/deneyler" },
  { nav: "setup", label: "Kurulum", to: "/kurulum" },
] as const;
// Fault experiments run only against the demo stack.
const navigationItems = computed(() => allNavigationItems.filter((item) => item.nav !== "experiments" || (workspace.current?.is_demo ?? true)));
const pageLabel = computed(() => route.meta.title ?? "Genel durum");
// Shown only when known and above zero; never a fabricated count.
const openIncidents = computed(() => {
  const value = overview.data?.open_incidents;
  return typeof value === "number" && value > 0 ? value : null;
});

watch(() => route.fullPath, () => { navOpen.value = false; });
watch(pageLabel, (label) => {
  document.documentElement.lang = "tr";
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
    if (!overview.data && !overview.loading) void overview.load();
  });
  // First visit in this browser starts the tour; a sign-in already lands on Ana sayfa.
  tour.startIfFirstVisit();
});
onBeforeUnmount(() => {
  document.removeEventListener("keydown", handleKeydown);
  applyDashboardTheme(document.documentElement, theme.value, false);
});
</script>

<template>
  <div class="dash-shell">
    <aside class="dash-sidebar" :class="{ 'dash-sidebar--closed': !navOpen }">
      <RouterLink class="dash-brand" to="/genel-durum" aria-label="SentinelAI, genel duruma git">
        <OwlMark :size="30" />
        <span>Sentinel<span>AI</span></span>
      </RouterLink>
      <button type="button" class="dash-menu-toggle" aria-controls="dash-navigation" :aria-expanded="navOpen" @click="navOpen = !navOpen">{{ navOpen ? "Menüyü kapat" : "Menü" }}</button>
      <nav id="dash-navigation" class="dash-nav" aria-label="Ana menü">
        <RouterLink v-for="item in navigationItems" :key="item.nav" :to="item.to" :data-tour="item.nav" :aria-current="route.meta.nav === item.nav ? 'page' : undefined">
          {{ item.label }}<span v-if="item.nav === 'incidents' && openIncidents" class="dash-nav-count">{{ openIncidents }} açık</span>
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
