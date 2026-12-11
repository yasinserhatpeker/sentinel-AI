<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { setPublicMetadata, usePublicPreferences } from "../composables/public-preferences";
import { dashboardHome, safeNextPath } from "../router/access";
import { useSessionStore } from "../stores/session";
import { useToastStore } from "../stores/toast";
import { ssoMessage } from "../sso/labels";
import { startUrl } from "../sso/service";
import { TelemetryApiError } from "../telemetry/types";

// Moved verbatim from App.vue; since then only the company sign-in entry was added (spec oidc-single-sign-on).
const route = useRoute();
const router = useRouter();
const session = useSessionStore();
const { locale } = usePublicPreferences();
watch(locale, (value) => setPublicMetadata("login", value), { immediate: true });
const loginCopy = computed(() => locale.value === "tr" ? {
  title: "Giriş", identifier: "Kullanıcı adı veya e-posta", identifierPlaceholder: "Kullanıcı adınızı veya e-posta adresinizi girin", password: "Parola", passwordPlaceholder: "Parolanızı girin", show: "Göster", hide: "Gizle", submit: "Giriş yap", error: "Giriş yapılamadı. Bilgilerinizi kontrol edip tekrar deneyin.", invalid: "Kullanıcı adı veya parola hatalı.", back: "Ana sayfaya dön", showPassword: "Parolayı göster", hidePassword: "Parolayı gizle",
  or: "ya da", sso: "Kurumsal giriş (SSO)", ssoProject: "Proje kısa adı", ssoPlaceholder: "Örneğin acme", ssoHelp: "Proje sahibinizin size verdiği kısa ad. Şirketinizin giriş sayfasına yönlendirilirsiniz.", ssoContinue: "Şirket hesabıyla devam et", ssoInvalid: "Proje kısa adı yalnızca küçük harf, rakam ve tire içerebilir.",
} : {
  title: "Sign in", identifier: "Username or email", identifierPlaceholder: "Enter your username or email address", password: "Password", passwordPlaceholder: "Enter your password", show: "Show", hide: "Hide", submit: "Sign in", error: "Sign in failed. Check your details and try again.", invalid: "Username or password is incorrect.", back: "Back to home", showPassword: "Show password", hidePassword: "Hide password",
  or: "or", sso: "Company sign-in (SSO)", ssoProject: "Project short name", ssoPlaceholder: "For example acme", ssoHelp: "The short name your project owner gave you. You'll go to your company's sign-in page.", ssoContinue: "Continue with company account", ssoInvalid: "The project short name may hold only lower-case letters, digits and hyphens.",
});
const identifier = ref(""); const password = ref(""); const showPassword = ref(false);
const loading = ref(false);
const toasts = useToastStore();
let errorToast = 0;

// Company sign-in (spec oidc-single-sign-on): the browser goes to the provider and comes back
// signed in, or back here with ?sso_error=<code>.
const ssoOpen = ref(false);
const ssoSlug = ref("");
const ssoLeaving = ref(false);
function continueWithSso() {
  if (errorToast) { toasts.dismiss(errorToast); errorToast = 0; }
  const target = startUrl(ssoSlug.value);
  if (!target) { errorToast = toasts.error(loginCopy.value.ssoInvalid); return; }
  ssoLeaving.value = true;
  window.location.assign(target);
}
onMounted(() => {
  const code = route.query.sso_error;
  if (typeof code === "string" && code) {
    errorToast = toasts.error(ssoMessage(code));
    ssoOpen.value = code !== "sso_link_required";
    void router.replace({ query: { ...route.query, sso_error: undefined } });
  }
});

// The only change to this screen: a failed sign-in is reported as a toast (approved 2026-12-05).
async function continueWithToken() {
  if (errorToast) { toasts.dismiss(errorToast); errorToast = 0; }
  loading.value = true;
  try {
    await session.signIn(identifier.value, password.value);
    await router.replace(safeNextPath(route.query.next) ?? dashboardHome);
  } catch (error) {
    // auth.ts carries the API error code as the message of a plain Error.
    const code = error instanceof TelemetryApiError ? error.code : error instanceof Error ? error.message : "request_failed";
    errorToast = toasts.error(code === "invalid_credentials" ? loginCopy.value.invalid : loginCopy.value.error);
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <main class="login-scene grid min-h-screen place-items-center overflow-hidden p-6 antialiased">
    <div class="login-scene-shapes" aria-hidden="true"><span v-for="shape in 9" :key="shape"></span></div>
    <section class="login-card relative w-full max-w-[550px] rounded-[24px] border border-white/85 bg-[#ffffff] px-[46px] pt-[50px] pb-[46px] shadow-[0_24px_70px_rgba(8, 18, 31, .3)] max-sm:px-7 max-sm:py-11" aria-labelledby="login-title">
      <RouterLink to="/" class="flex items-center justify-center gap-3 text-[40px] leading-none font-extrabold tracking-[-.07em] text-[#1c3b62] max-sm:text-[32px]" aria-label="SentinelAI ana sayfa"><img :src="'/sentinelai-mark.svg'" class="h-11 w-11 shrink-0 max-sm:h-9 max-sm:w-9" alt="" /><span>sentinel<span class="text-sentinel-accent">AI</span></span></RouterLink>
      <h1 id="login-title" class="mt-[46px] mb-[30px] text-[30px] font-medium tracking-[-.045em] text-[#353b42]">{{ loginCopy.title }}</h1>
      <form class="grid gap-2" @submit.prevent="continueWithToken">
        <label class="grid gap-[7px] text-sm font-semibold text-[#5c646e]" for="identifier">{{ loginCopy.identifier }}
          <input id="identifier" v-model="identifier" class="min-h-[52px] w-full rounded-lg border border-[#bfc4ca] bg-white px-3.5 text-[15px] text-[#1a2533] placeholder:text-[#88919b] outline-offset-2 focus:border-sentinel-accent focus:ring-3 focus:ring-sentinel-accent/15 focus:outline-none" type="text" autocomplete="username" :placeholder="loginCopy.identifierPlaceholder" required autofocus />
        </label>
        <label class="grid gap-[7px] text-sm font-semibold text-[#5c646e]" for="password">{{ loginCopy.password }}</label>
        <div class="relative">
          <input id="password" v-model="password" class="min-h-[52px] w-full rounded-lg border border-[#bfc4ca] bg-white py-0 pr-[76px] pl-3.5 text-[15px] text-[#1a2533] placeholder:text-[#88919b] outline-offset-2 focus:border-sentinel-accent focus:ring-3 focus:ring-sentinel-accent/15 focus:outline-none" :type="showPassword ? 'text' : 'password'" autocomplete="current-password" :placeholder="loginCopy.passwordPlaceholder" required />
          <button class="absolute top-1/2 right-[7px] min-h-[34px] -translate-y-1/2 rounded-md border-0 bg-transparent px-2 text-xs font-bold text-[#3e536d]" type="button" :aria-label="showPassword ? loginCopy.hidePassword : loginCopy.showPassword" @click="showPassword = !showPassword">{{ showPassword ? loginCopy.hide : loginCopy.show }}</button>
        </div>
        <button class="mt-[13px] min-h-[52px] rounded-lg border border-sentinel-primary bg-sentinel-primary px-4 text-[15px] font-semibold text-white transition-colors hover:bg-[#17375e] disabled:cursor-wait disabled:opacity-65" :disabled="loading">{{ loginCopy.submit }}</button>
      </form>
      <div class="mt-6 flex items-center gap-3 text-xs font-semibold tracking-wide text-[#88919b] uppercase" aria-hidden="true"><span class="h-px flex-1 bg-[#dfe3e8]"></span>{{ loginCopy.or }}<span class="h-px flex-1 bg-[#dfe3e8]"></span></div>
      <button v-if="!ssoOpen" type="button" class="mt-5 min-h-[52px] w-full rounded-lg border border-[#bfc4ca] bg-white px-4 text-[15px] font-semibold text-[#1c3b62] transition-colors hover:border-sentinel-accent" @click="ssoOpen = true">{{ loginCopy.sso }}</button>
      <form v-else class="mt-5 grid gap-2" @submit.prevent="continueWithSso">
        <label class="grid gap-[7px] text-sm font-semibold text-[#5c646e]" for="sso-project">{{ loginCopy.ssoProject }}
          <input id="sso-project" v-model="ssoSlug" class="min-h-[52px] w-full rounded-lg border border-[#bfc4ca] bg-white px-3.5 text-[15px] text-[#1a2533] placeholder:text-[#88919b] outline-offset-2 focus:border-sentinel-accent focus:ring-3 focus:ring-sentinel-accent/15 focus:outline-none" type="text" autocomplete="organization" autocapitalize="none" spellcheck="false" maxlength="48" :placeholder="loginCopy.ssoPlaceholder" aria-describedby="sso-help" required />
        </label>
        <p id="sso-help" class="m-0 text-[13px] leading-normal text-[#6b737d]">{{ loginCopy.ssoHelp }}</p>
        <button class="mt-[9px] min-h-[52px] rounded-lg border border-[#1c3b62] bg-white px-4 text-[15px] font-semibold text-[#1c3b62] transition-colors hover:bg-[#f1f5fa] disabled:cursor-wait disabled:opacity-65" :disabled="ssoLeaving">{{ loginCopy.ssoContinue }}</button>
      </form>
      <RouterLink to="/" class="mt-7 inline-block text-sm font-semibold text-[#2463a6] underline decoration-[#a2aebc] underline-offset-4">{{ loginCopy.back }}</RouterLink>
    </section>
  </main>
</template>
