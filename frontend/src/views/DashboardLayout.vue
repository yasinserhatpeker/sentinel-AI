<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { useScopeStore } from "../stores/scope";
import { useSessionStore } from "../stores/session";

const route = useRoute();
const router = useRouter();
const session = useSessionStore();
const scope = useScopeStore();
const userMenuOpen = ref(false);
const mobileNavOpen = ref(false);
const userMenuRoot = ref<HTMLElement | null>(null);

const navigationItems = [
  { nav: "overview", label: "Genel durum", to: "/genel-durum" },
  { nav: "service", label: "Servisler", to: "/servisler" },
  { nav: "incidents", label: "Olaylar", to: "/olaylar" },
] as const;
const pageLabel = computed(() => route.meta.title ?? "Genel durum");

watch(() => route.fullPath, () => {
  mobileNavOpen.value = false;
  userMenuOpen.value = false;
});
watch(pageLabel, (label) => {
  document.documentElement.lang = "tr";
  document.title = `SentinelAI · ${label}`;
}, { immediate: true });
// An expired session that cannot be refreshed returns to login and back here afterwards.
watch(() => session.isAuthenticated, (authenticated) => {
  if (!authenticated) void router.replace({ path: "/login", query: { next: route.fullPath } });
});

function go(to: string) {
  void router.push(to);
}

function handleUserMenuOutside(event: PointerEvent) {
  if (!userMenuOpen.value) return;
  if (event.target instanceof Node && userMenuRoot.value?.contains(event.target)) return;
  userMenuOpen.value = false;
}
function handleGlobalKeydown(event: KeyboardEvent) {
  if (event.key === "Escape") { userMenuOpen.value = false; mobileNavOpen.value = false; }
}

async function signOut() {
  userMenuOpen.value = false;
  await session.signOut().catch(() => undefined);
  scope.reset();
  await router.replace("/");
}

onMounted(() => {
  document.addEventListener("pointerdown", handleUserMenuOutside);
  document.addEventListener("keydown", handleGlobalKeydown);
  void scope.loadServices();
});
onBeforeUnmount(() => {
  document.removeEventListener("pointerdown", handleUserMenuOutside);
  document.removeEventListener("keydown", handleGlobalKeydown);
});
</script>

<template>
  <div class="portal-shell">
    <aside class="portal-sidebar">
      <div class="portal-sidebar-top">
        <button type="button" class="portal-brand" aria-label="Genel duruma git" @click="go('/genel-durum')"><img :src="'/sentinelai-mark.svg'" class="mr-2 h-8 w-8 shrink-0" alt="" />sentinel<span>AI</span></button>
        <button type="button" class="portal-menu-toggle" aria-controls="portal-navigation" :aria-expanded="mobileNavOpen" @click="mobileNavOpen = !mobileNavOpen">{{ mobileNavOpen ? 'Menüyü kapat' : 'Menü' }}</button>
      </div>
      <nav id="portal-navigation" class="portal-nav" :class="{ 'portal-nav--mobile-closed': !mobileNavOpen }" aria-label="Ana navigasyon">
        <button v-for="item in navigationItems" :key="item.nav" :class="{ active: route.meta.nav === item.nav }" :aria-current="route.meta.nav === item.nav ? 'page' : undefined" @click="go(item.to)">{{ item.label }}</button>
      </nav>
    </aside>
    <section class="portal-stage" id="dashboard">
      <header class="portal-header">
        <div class="portal-page-context"><strong>{{ pageLabel }}</strong></div>
        <button type="button" class="portal-help-link" :aria-current="route.name === 'guide' ? 'page' : undefined" @click="go('/rehber')">Nasıl kullanılır?</button>
        <div ref="userMenuRoot" class="portal-user-menu">
          <button type="button" class="portal-user-trigger" aria-label="Kullanıcı menüsü" :aria-expanded="userMenuOpen" @click="userMenuOpen = !userMenuOpen">
            <span class="portal-user-avatar" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="8" r="3.5"/><path d="M5.5 20c.6-4 3-6 6.5-6s5.9 2 6.5 6"/></svg>
            </span>
            <svg class="portal-user-chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="m7 10 5 5 5-5"/></svg>
          </button>
          <div v-if="userMenuOpen" class="portal-user-dropdown">
            <div><span>{{ session.role === 'developer' ? 'Geliştirici' : 'Operatör' }}</span><strong>{{ session.username }}</strong></div>
            <button type="button" @click="signOut">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M10 5H5v14h5M14 8l4 4-4 4M8 12h10"/></svg>
              Çıkış yap
            </button>
          </div>
        </div>
      </header>
      <main class="portal-main">
        <div class="dashboard-content">
          <RouterView />
        </div>
      </main>
    </section>
  </div>
</template>
