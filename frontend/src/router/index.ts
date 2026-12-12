import type { Pinia } from "pinia";
import { createRouter, createWebHistory, type RouteRecordRaw } from "vue-router";

import { useSessionStore } from "../stores/session";
import { anomaliesRedirect, dashboardHome, invitationRedirect, resolveAccess } from "./access";

declare module "vue-router" {
  interface RouteMeta {
    requiresAuth?: boolean;
    redirectIfAuthenticated?: boolean;
    title?: string;
    nav?: "home" | "overview" | "service" | "incidents" | "notifications" | "experiments" | "setup" | "team" | "history" | "settings" | "profile";
  }
}

const routes: RouteRecordRaw[] = [
  { path: "/", name: "landing", component: () => import("../views/LandingView.vue"), meta: { redirectIfAuthenticated: true } },
  { path: "/login", name: "login", component: () => import("../views/LoginView.vue"), meta: { redirectIfAuthenticated: true } },
  { path: "/contact", name: "contact", component: () => import("../views/ContactView.vue") },
  { path: "/kayit", name: "signup", component: () => import("../views/SignupView.vue"), meta: { redirectIfAuthenticated: true } },
  // Earlier builds placed the dashboard at /app; keep old bookmarks working.
  { path: "/app", redirect: dashboardHome },
  {
    path: "/panel",
    component: () => import("../views/DashboardLayout.vue"),
    redirect: dashboardHome,
    meta: { requiresAuth: true },
    children: [
      { path: "/ana-sayfa", name: "home", component: () => import("../views/HomeView.vue"), meta: { title: "Ana sayfa", nav: "home" } },
      { path: "/genel-durum", name: "overview", component: () => import("../views/OverviewView.vue"), meta: { title: "Genel durum", nav: "overview" } },
      { path: "/servisler/:name?", name: "service", component: () => import("../views/ServiceDetailView.vue"), meta: { title: "Servisler", nav: "service" } },
      { path: "/olaylar/:id?", name: "incidents", component: () => import("../views/IncidentsView.vue"), meta: { title: "Olaylar", nav: "incidents" } },
      { path: "/deneyler", name: "experiments", component: () => import("../views/ExperimentsView.vue"), meta: { title: "Deneyler", nav: "experiments" } },
      { path: "/kurulum", name: "setup", component: () => import("../views/SetupView.vue"), meta: { title: "Kurulum", nav: "setup" } },
      { path: "/ekip", name: "team", component: () => import("../views/TeamView.vue"), meta: { title: "Ekip", nav: "team" } },
      { path: "/bildirimler", name: "notifications", component: () => import("../views/NotificationsView.vue"), meta: { title: "Bildirimler", nav: "notifications" } },
      { path: "/ayarlar", name: "settings", component: () => import("../views/SettingsView.vue"), meta: { title: "Ayarlar", nav: "settings" } },
      { path: "/profil", name: "profile", component: () => import("../views/ProfileView.vue"), meta: { title: "Profil", nav: "profile" } },
      { path: "/gecmis", name: "history", component: () => import("../views/HistoryView.vue"), meta: { nav: "history" } },
      // An invitation link; the token is in the fragment and is read once by the page.
      { path: "/katil", name: "join", component: () => import("../views/JoinView.vue"), meta: { title: "Davet" } },
      { path: "/anomaliler", name: "anomalies", redirect: (to) => anomaliesRedirect(to.query) },
      // The old guide became Ana sayfa; keep old bookmarks working.
      { path: "/rehber", name: "guide", redirect: "/ana-sayfa" },
    ],
  },
  { path: "/:pathMatch(.*)*", name: "not-found", component: () => import("../views/NotFoundView.vue") },
];

export function createAppRouter(pinia: Pinia) {
  const router = createRouter({
    history: createWebHistory(),
    routes,
    scrollBehavior: (to, _from, saved) => {
      if (saved) return saved;
      // In-page anchors (landing sections) scroll to their section instead of the top.
      if (to.hash) return { el: to.hash, behavior: "smooth" };
      return { top: 0 };
    },
  });
  router.beforeEach(async (to) => {
    // An invitation token leaves the address before any redirect can copy it into a query.
    const joinWithoutToken = invitationRedirect(to);
    if (joinWithoutToken) return joinWithoutToken;
    const requiresAuth = to.matched.some((record) => record.meta.requiresAuth);
    const redirectIfAuthenticated = Boolean(to.meta.redirectIfAuthenticated);
    if (!requiresAuth && !redirectIfAuthenticated) return true;
    const session = useSessionStore(pinia);
    if (requiresAuth) session.beginRestore();
    const authenticated = await session.restore();
    return resolveAccess({ fullPath: to.fullPath, requiresAuth, redirectIfAuthenticated, next: to.query.next }, authenticated);
  });
  // The auth transition screen stays up until the page it was waiting for is shown.
  router.afterEach((to) => {
    useSessionStore(pinia).settleTransition(to.matched.some((record) => record.meta.requiresAuth));
  });
  router.onError(() => useSessionStore(pinia).settleTransition(false));
  return router;
}
