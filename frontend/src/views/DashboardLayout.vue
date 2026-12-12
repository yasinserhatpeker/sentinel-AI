<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import BrandMark from "../components/shared/BrandMark.vue";
import { pageFade } from "../composables/page-motion";
import { applyDashboardTheme, usePublicPreferences } from "../composables/public-preferences";
import DetectionNotice from "../components/dashboard/DetectionNotice.vue";
import SentinelTour from "../components/dashboard/SentinelTour.vue";
import AccountMenu from "../components/dashboard/AccountMenu.vue";
import LanguageSwitch from "../components/dashboard/LanguageSwitch.vue";
import QuickJump from "../components/dashboard/QuickJump.vue";
import ThemeToggle from "../components/dashboard/ThemeToggle.vue";
import ShortcutHelp from "../components/dashboard/ShortcutHelp.vue";
import { usePeopleStore } from "../stores/people";
import { useShortcuts } from "../composables/shortcuts";
import NavIcon from "../components/dashboard/NavIcon.vue";
import ProjectMenu from "../components/dashboard/ProjectMenu.vue";
import { useNotificationsStore } from "../stores/notifications";
import { useOverviewStore } from "../stores/overview";
import { useServiceMapStore } from "../stores/service-map";
import { useScopeStore } from "../stores/scope";
import { useSessionStore } from "../stores/session";
import { useTourStore } from "../stores/tour";
import { pageHead, setPageHead } from "../stores/page-head";
import { useWorkspaceStore } from "../stores/workspace";
import { defineCopy } from "../i18n";
import { navLabels, navLines, type NavKey } from "../i18n/nav";
import { dashboardHome } from "../router/access";
import { unreadBadge } from "../notifications/labels";
import { UPGRADE_PATH } from "../workspace/plan";

const copy = defineCopy({
  tr: { brand: "SentinelAI, genel duruma git", closeMenu: "Menüyü kapat", menu: "Menü", mainMenu: "Ana menü", savedViews: "Kayıtlı görünümler", unread: (count: number) => `${count} okunmamış`, upgrade: "Premium'a yükseltin" },
  en: { brand: "SentinelAI, go to overview", closeMenu: "Close menu", menu: "Menu", mainMenu: "Main menu", savedViews: "Saved views", unread: (count: number) => `${count} unread`, upgrade: "Upgrade to Premium" },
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
// "g" then a letter only opens pages this person can see in the side menu.
const people = usePeopleStore();
// Saved views belong to one project, so switching projects lists that project's views.
watch(() => workspace.current?.slug, (slug, previous) => { if (slug && previous && slug !== previous) void people.loadViews(); });
const { helpOpen } = useShortcuts((path) => navigationGroups.value.some((group) => group.some((item) => item.to === path)));
const canSeeSettings = computed(() => navigationGroups.value.some((group) => group.some((item) => item.nav === "settings")));
const settingsLabel = computed(() => navLabels().settings);
const pageLabel = computed(() => navLabels()[pageNav.value] ?? navLabels().overview);
const pageLine = computed(() => navLines()[pageNav.value] ?? "");

watch(() => route.fullPath, () => { navOpen.value = false; });
// A page sentence belongs to one page; the next page sets its own.
watch(() => route.name, () => setPageHead(null));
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
    void people.loadViews();
  });
  // Language and theme follow the person to any browser (spec dashboard-saved-views-and-ownership).
  void people.loadProfile();
  // First visit in this browser starts the tour.
  tour.startIfFirstVisit();
});
onBeforeUnmount(() => {
  document.removeEventListener("keydown", handleKeydown);
  notifications.stop();
  // Signing out leaves the dashboard; the next person must not see this one's views or name.
  people.reset();
  applyDashboardTheme(document.documentElement, theme.value, false);
});
</script>

<template>
  <div class="dash-shell">
    <aside class="dash-sidebar" :class="{ 'dash-sidebar--closed': !navOpen }">
      <RouterLink class="dash-brand" :to="dashboardHome" :aria-label="copy().brand">
        <BrandMark :size="24" />
        <span class="wordmark">SentinelAI</span>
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
          <template v-if="group.some((item) => item.nav === 'incidents') && people.views.length">
            <ul class="dash-nav-views" :aria-label="copy().savedViews">
              <li v-for="view in people.views" :key="view.id">
                <RouterLink class="dash-nav-sub" :to="{ name: 'incidents', query: { gorunum: view.id } }" :aria-current="route.query.gorunum === view.id ? 'page' : undefined">{{ view.name }}</RouterLink>
              </li>
            </ul>
          </template>
        </div>
      </nav>
      <div v-if="workspace.canUpgrade" class="dash-sidebar-foot">
        <RouterLink :to="UPGRADE_PATH" class="dash-btn dash-btn--secondary dash-btn--sm"><NavIcon name="upgrade" />{{ copy().upgrade }}</RouterLink>
      </div>
    </aside>
    <main id="dashboard" class="dash-main">
      <header class="dash-topbar">
        <QuickJump :pages="navigationGroups.flat()" />
        <div class="dash-topbar-tools">
          <LanguageSwitch />
          <ThemeToggle />
          <RouterLink v-if="canSeeSettings" class="dash-icon-btn" to="/ayarlar" :aria-label="settingsLabel" :title="settingsLabel"><NavIcon name="settings" /></RouterLink>
          <span class="dash-topbar-sep" aria-hidden="true"></span>
          <AccountMenu :can-see-settings="canSeeSettings" @shortcuts="helpOpen = true" />
        </div>
      </header>
      <div class="dash-body">
      <header class="dash-head">
        <div class="dash-head-text">
          <h1 v-if="pageHead"><template v-for="(part, index) in pageHead.parts" :key="index"><span v-if="part.off" class="is-off">{{ part.text }}</span><template v-else>{{ part.text }}</template></template></h1>
          <h1 v-else>{{ pageLabel }}</h1>
          <p v-if="pageHead ? pageHead.line : pageLine">{{ pageHead ? pageHead.line : pageLine }}</p>
        </div>
        <div class="dash-head-tools">
          <div id="dash-head-actions" class="dash-head-actions"></div>
        </div>
      </header>
      <div class="dash-content page-stage">
        <RouterView v-if="workspace.ready" v-slot="{ Component }">
          <Transition name="page" v-bind="pageFade">
            <div :key="String(route.meta.nav ?? route.path)" class="page dash-page">
              <component :is="Component" />
            </div>
          </Transition>
        </RouterView>
      </div>
      </div>
    </main>
    <SentinelTour />
    <ShortcutHelp :open="helpOpen" @close="helpOpen = false" />
    <DetectionNotice />
  </div>
</template>
