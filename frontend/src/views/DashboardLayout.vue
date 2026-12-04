<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import OwlMark from "../components/dashboard/OwlMark.vue";
import SentinelTour from "../components/dashboard/SentinelTour.vue";
import { dashboardHome } from "../router/access";
import { useOverviewStore } from "../stores/overview";
import { useScopeStore } from "../stores/scope";
import { useSessionStore } from "../stores/session";
import { useTourStore } from "../stores/tour";

const route = useRoute();
const router = useRouter();
const session = useSessionStore();
const scope = useScopeStore();
const overview = useOverviewStore();
const tour = useTourStore();
const accountOpen = ref(false);
const navOpen = ref(false);
const accountRoot = ref<HTMLElement | null>(null);

const navigationItems = [
  { nav: "home", label: "Ana sayfa", to: "/ana-sayfa" },
  { nav: "overview", label: "Genel durum", to: "/genel-durum" },
  { nav: "service", label: "Servisler", to: "/servisler" },
  { nav: "incidents", label: "Olaylar", to: "/olaylar" },
  { nav: "experiments", label: "Deneyler", to: "/deneyler" },
] as const;
const pageLabel = computed(() => route.meta.title ?? "Genel durum");
// Shown only when known and above zero; never a fabricated count.
const openIncidents = computed(() => {
  const value = overview.data?.open_incidents;
  return typeof value === "number" && value > 0 ? value : null;
});
const initials = computed(() => (session.username || "?").slice(0, 2).toUpperCase());

watch(() => route.fullPath, () => { navOpen.value = false; accountOpen.value = false; });
watch(pageLabel, (label) => {
  document.documentElement.lang = "tr";
  document.title = `SentinelAI · ${label}`;
}, { immediate: true });
// An expired session that cannot be refreshed returns to login and back here afterwards.
watch(() => session.isAuthenticated, (authenticated) => {
  if (!authenticated) void router.replace({ path: "/login", query: { next: route.fullPath } });
});

function handleOutside(event: PointerEvent) {
  if (!accountOpen.value) return;
  if (event.target instanceof Node && accountRoot.value?.contains(event.target)) return;
  accountOpen.value = false;
}
function handleKeydown(event: KeyboardEvent) {
  if (event.key === "Escape") { accountOpen.value = false; navOpen.value = false; }
}

async function signOut() {
  accountOpen.value = false;
  await session.signOut().catch(() => undefined);
  scope.reset();
  await router.replace("/");
}

onMounted(() => {
  document.addEventListener("pointerdown", handleOutside);
  document.addEventListener("keydown", handleKeydown);
  void scope.loadServices();
  if (!overview.data && !overview.loading) void overview.load();
  // First visit in this browser: open Ana sayfa (unless a deep link was asked for) and start the tour.
  if (tour.startIfFirstVisit() && route.path === dashboardHome) void router.replace("/ana-sayfa");
});
onBeforeUnmount(() => {
  document.removeEventListener("pointerdown", handleOutside);
  document.removeEventListener("keydown", handleKeydown);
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
      <div ref="accountRoot" class="dash-account">
        <div v-if="accountOpen" class="dash-account-menu">
          <button type="button" @click="router.push('/ana-sayfa')">Nasıl kullanılır?</button>
          <button type="button" @click="signOut">Çıkış yap</button>
        </div>
        <button type="button" class="dash-account-trigger" aria-label="Hesap menüsü" :aria-expanded="accountOpen" @click="accountOpen = !accountOpen">
          <span class="dash-avatar" aria-hidden="true">{{ initials }}</span>
          <span class="dash-account-text"><strong>{{ session.username }}</strong><span>{{ session.role === 'developer' ? 'Geliştirici' : 'Operatör' }}</span></span>
        </button>
      </div>
    </aside>
    <main id="dashboard" class="dash-main">
      <h1 class="sr-only">{{ pageLabel }}</h1>
      <div class="dash-content">
        <RouterView />
      </div>
    </main>
    <SentinelTour />
  </div>
</template>
