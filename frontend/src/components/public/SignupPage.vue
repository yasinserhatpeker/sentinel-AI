<script setup lang="ts">
import { computed, reactive, ref } from "vue";
import { useRouter } from "vue-router";

import ThemeToggle from "./ThemeToggle.vue";
import LanguageMenu from "./LanguageMenu.vue";
import { useSessionStore } from "../../stores/session";
import { signupMessage } from "../../workspace/plan";

const props = defineProps<{ locale: "tr" | "en"; theme: "light" | "dark" }>();
const emit = defineEmits<{ "change-locale": [locale: "tr" | "en"]; "toggle-theme": [] }>();
const copy = {
  tr: {
    back: "Ana sayfaya dön", login: "Giriş yap", eyebrow: "Ücretsiz plan",
    title: "Üç servise kadar ücretsiz başlayın.",
    body: "Hesabınızı açın, kurulum sayfasından bir anahtar alın ve OpenTelemetry Collector ayarınıza ekleyin. Sentinel ilk ölçümler geldiği anda servislerinizi izlemeye başlar.",
    points: ["3 servise kadar ücretsiz", "Kart bilgisi istenmez", "Daha fazla servis için Premium'a geçebilirsiniz"],
    formTitle: "Hesap oluşturun", formBody: "Kişisel kullanım ve küçük ekipler için. Kurumsal ihtiyaçlar için ekibimizle görüşün.",
    name: "Ad soyad", email: "E-posta", password: "Parola", passwordHint: "En az 12 karakter", workspace: "Çalışma alanı adı", workspacePlaceholder: "Örneğin ekip ya da proje adı",
    show: "Göster", hide: "Gizle", submit: "Ücretsiz hesap oluştur", submitting: "Hesap oluşturuluyor",
    haveAccount: "Zaten hesabınız var mı?", enterprise: "Kurumsal kullanım için ekibimizle görüşün",
  },
  en: {
    back: "Back to home", login: "Sign in", eyebrow: "Free plan",
    title: "Start free with up to three services.",
    body: "Create your account, get a key from the setup page and add it to your OpenTelemetry Collector. Sentinel starts watching your services as soon as the first measurements arrive.",
    points: ["Free for up to 3 services", "No card required", "Move to Premium for more services"],
    formTitle: "Create your account", formBody: "For personal use and small teams. For organisations, talk to our team.",
    name: "Full name", email: "Email", password: "Password", passwordHint: "At least 12 characters", workspace: "Workspace name", workspacePlaceholder: "For example a team or project name",
    show: "Show", hide: "Hide", submit: "Create free account", submitting: "Creating account",
    haveAccount: "Already have an account?", enterprise: "Talk to our team about enterprise use",
  },
} as const;
const t = computed(() => copy[props.locale]);
const router = useRouter();
const session = useSessionStore();
const form = reactive({ name: "", email: "", password: "", workspace: "" });
const showPassword = ref(false);
const loading = ref(false);
const errorCode = ref("");

async function submit() {
  errorCode.value = "";
  loading.value = true;
  try {
    await session.signUp({ name: form.name, email: form.email, password: form.password, workspace_name: form.workspace || form.name });
    await router.replace("/kurulum");
  } catch (error) {
    errorCode.value = error instanceof Error ? error.message : "request_failed";
  } finally {
    loading.value = false;
  }
}
const inputClass = "min-h-12 w-full min-w-0 rounded-md border border-control-line bg-control px-3 text-ink placeholder:text-muted focus:border-primary focus:outline-none focus:ring-3 focus:ring-primary/30";
</script>

<template>
  <div :class="{ dark: theme === 'dark' }" class="min-h-screen bg-surface font-sans text-ink">
    <header class="border-b border-line">
      <div class="mx-auto flex min-h-20 w-[calc(100%-36px)] max-w-[1380px] flex-wrap items-center gap-4 py-3 sm:w-[calc(100%-72px)]">
        <RouterLink to="/" class="mr-auto inline-flex items-center gap-2 text-[28px] font-extrabold leading-none tracking-[-.06em] text-heading"><img :src="'/sentinelai-mark.svg'" class="h-9 w-9 shrink-0" alt="" /><span>sentinel<span class="text-accent">AI</span></span></RouterLink>
        <ThemeToggle :theme="theme" :locale="locale" @toggle="emit('toggle-theme')" />
        <LanguageMenu :locale="locale" @change="emit('change-locale', $event)" />
        <RouterLink to="/login" class="text-sm font-semibold text-link underline underline-offset-4 hover:text-heading">{{ t.login }}</RouterLink>
      </div>
    </header>
    <main class="mx-auto grid w-[calc(100%-36px)] max-w-[1380px] gap-9 pt-6 pb-12 sm:w-[calc(100%-72px)] lg:grid-cols-[.95fr_1.05fr] lg:gap-16 lg:pt-8 lg:pb-20">
      <section aria-labelledby="signup-title">
        <RouterLink to="/" class="text-sm font-semibold text-link hover:underline">← {{ t.back }}</RouterLink>
        <p class="mt-12 text-sm font-bold tracking-[.08em] text-accent uppercase">{{ t.eyebrow }}</p>
        <h1 id="signup-title" class="mt-4 max-w-[680px] font-serif text-[clamp(40px,5vw,72px)] leading-[1.08] font-medium tracking-[-.04em] text-heading">{{ t.title }}</h1>
        <p class="mt-8 max-w-[600px] text-base leading-[1.8] text-muted sm:text-lg">{{ t.body }}</p>
        <ul class="mt-8 grid max-w-[600px] gap-3">
          <li v-for="point in t.points" :key="point" class="flex items-center gap-3 text-base text-ink"><span class="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-primary/12 text-primary" aria-hidden="true">✓</span>{{ point }}</li>
        </ul>
      </section>
      <section class="rounded-xl border border-line bg-surface-alt p-6 sm:p-9 lg:p-12" aria-labelledby="signup-form-title">
        <h2 id="signup-form-title" class="font-serif text-[clamp(30px,3vw,42px)] font-medium tracking-[-.03em] text-heading">{{ t.formTitle }}</h2>
        <p class="mt-3 max-w-[530px] text-sm leading-relaxed text-muted">{{ t.formBody }} <RouterLink to="/contact" class="font-semibold text-link underline underline-offset-4">{{ t.enterprise }}</RouterLink></p>
        <form class="mt-9 grid gap-5" @submit.prevent="submit">
          <label class="grid gap-2 text-sm font-semibold">{{ t.name }} *<input v-model.trim="form.name" required autocomplete="name" maxlength="96" :class="inputClass" /></label>
          <label class="grid gap-2 text-sm font-semibold">{{ t.email }} *<input v-model.trim="form.email" required type="email" autocomplete="email" maxlength="254" placeholder="name@example.com" :class="inputClass" /></label>
          <div class="grid gap-2 text-sm font-semibold">
            <label for="signup-password">{{ t.password }} *</label>
            <div class="relative">
              <input id="signup-password" v-model="form.password" required minlength="12" maxlength="128" :type="showPassword ? 'text' : 'password'" autocomplete="new-password" aria-describedby="signup-password-hint" :class="[inputClass, 'pr-[76px]']" />
              <button type="button" class="absolute top-1/2 right-[7px] min-h-[34px] -translate-y-1/2 rounded-md bg-transparent px-2 text-xs font-bold text-link" :aria-pressed="showPassword" @click="showPassword = !showPassword">{{ showPassword ? t.hide : t.show }}</button>
            </div>
            <span id="signup-password-hint" class="text-xs font-normal text-muted">{{ t.passwordHint }}</span>
          </div>
          <label class="grid gap-2 text-sm font-semibold">{{ t.workspace }}<input v-model.trim="form.workspace" maxlength="96" autocomplete="organization" :placeholder="t.workspacePlaceholder" :class="inputClass" /></label>
          <div>
            <button type="submit" class="min-h-12 rounded-lg bg-primary px-6 text-sm font-bold text-on-primary hover:bg-primary-hover focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-focus disabled:cursor-wait disabled:opacity-65" :disabled="loading">{{ loading ? t.submitting : t.submit }}</button>
            <p v-if="errorCode" class="mt-4 text-sm text-danger" role="alert">{{ signupMessage(errorCode) }}</p>
            <p class="mt-6 text-sm text-muted">{{ t.haveAccount }} <RouterLink to="/login" class="font-semibold text-link underline underline-offset-4">{{ t.login }}</RouterLink></p>
          </div>
        </form>
      </section>
    </main>
  </div>
</template>
