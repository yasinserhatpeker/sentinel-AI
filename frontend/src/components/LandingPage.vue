<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from "vue";
import ThemeToggle from "./ThemeToggle.vue";
import LandingPreview from "./LandingPreview.vue";
import LanguageMenu from "./LanguageMenu.vue";

const props = defineProps<{ locale: "tr" | "en"; theme: "light" | "dark" }>();
const emit = defineEmits<{ "change-locale": [locale: "tr" | "en"]; "toggle-theme": [] }>();
const year = new Date().getFullYear();
const translations = {
  tr: {
    skip: "İçeriğe geç", howNav: "Nasıl çalışır?", previewNav: "Panel", audienceNav: "Kimler için?", login: "Giriş yap", access: "Erişim isteyin",
    home: "SentinelAI ana sayfa", sections: "Sayfa bölümleri", menuOpen: "Menüyü aç", menuClose: "Menüyü kapat",
    heroBefore: "Bir serviste sorun olduğunda,", heroEmphasis: "ne değiştiğini", heroAfter: "görün.",
    heroBody: "SentinelAI servis ölçümlerini ve ilişkili olayları bir araya getirir. Hangi servisin etkilendiğini, neyin değiştiğini ve hangi kanıtı incelemeniz gerektiğini tek akışta gösterir.",
    learn: "Nasıl çalıştığını gör",
    howTitle: "Ölçümleri olaylarla birlikte inceleyin.", howBody: "Ham sayılara bakıp sorunu tahmin etmek yerine, ilgili sinyalleri sırayla inceleyin.",
    steps: [
      { title: "Servisleri izleyin", description: "Yanıt süresi, hata oranı, işlemci, veritabanı ve kuyruk ölçümlerini servis bağlamında görün." },
      { title: "İlişkili olayları bulun", description: "Yakın zamanda ve bağımlı servislerde oluşan anomali kararlarını tek olay altında takip edin." },
      { title: "Kanıtlarla ilerleyin", description: "İlgili ölçümleri ve istek kayıtlarını inceleyin. Yapay zekâ önerisini incelemeye başlangıç olarak kullanın." },
    ],
    featureTitle: "Bir olayda neler olduğunu görün.", featureBody: "Olay sayfasında etkilenen servisleri, zaman çizelgesini ve kararın dayandığı ölçümleri birlikte takip edin. Olası neden ve sonraki adım önerilerini incelemeye başlarken kullanın. Karar vermeden önce kanıtları siz de kontrol edin.", featureLink: "Olay ekranına giriş yap",
    featureItems: [
      { title: "Etkiyi görün", description: "Hangi servisin ne zaman etkilendiğini belirleyin." },
      { title: "Kanıtı karşılaştırın", description: "Ölçümleri ve istek kayıtlarını aynı zaman aralığında değerlendirin." },
      { title: "Sonraki adımı seçin", description: "Önerilen kontrolleri ekibinizin gözlemleriyle doğrulayın." },
    ],
    previewAlt: "SentinelAI genel durum ekranı: servislerin sağlık durumu, gecikme ve hata ölçümleri",
    previewCaption: "Görüntü, yerel demo ortamındaki gerçek servis trafiğinden alınmıştır.",
    audienceTitle: "Servislerin çalışmasından sorumlu ekipler için.",
    audiences: [
      { title: "Operasyon ekipleri", description: "Açık olayları, önem düzeyini ve son durumu tek yerden takip edin." },
      { title: "Yazılım ekipleri", description: "Servis bağımlılıklarını ve sorunun başladığı dönemdeki teknik kanıtları inceleyin." },
      { title: "Sistem sorumluları", description: "Servis sağlığını ve olayların zaman çizelgesini tek ekranda görün." },
    ],
    contactTitle: "Ekibiniz neyi izlemek istiyor?", contactLink: "Ekiple görüş",
    copyright: "Tüm hakları saklıdır.",
  },
  en: {
    skip: "Skip to content", howNav: "How it works", previewNav: "Dashboard", audienceNav: "Who it's for", login: "Sign in", access: "Request access",
    home: "SentinelAI home", sections: "Page sections", menuOpen: "Open menu", menuClose: "Close menu",
    heroBefore: "When a service has a problem,", heroEmphasis: "see what", heroAfter: "changed.",
    heroBody: "SentinelAI brings service metrics and related incidents together. See which service is affected, what changed, and which evidence deserves a closer look.",
    learn: "See how it works",
    howTitle: "Review metrics alongside incidents.", howBody: "Follow the related signals instead of guessing from raw numbers.",
    steps: [
      { title: "Watch your services", description: "See latency, errors, CPU, database, and queue measurements in service context." },
      { title: "Find related incidents", description: "Track anomaly decisions from nearby times and dependent services in one incident." },
      { title: "Follow the evidence", description: "Review the related measurements and request records. Use AI suggestions as a starting point for investigation." },
    ],
    featureTitle: "See what happened in an incident.", featureBody: "Follow affected services, the timeline, and the measurements behind a decision on one incident page. Use suggested causes and next steps to start your investigation. Check the evidence before you act.", featureLink: "Sign in to view incidents",
    featureItems: [
      { title: "See the impact", description: "Identify which service was affected and when." },
      { title: "Compare the evidence", description: "Review measurements and request records from the same time period." },
      { title: "Choose the next step", description: "Verify suggested checks against your team's observations." },
    ],
    previewAlt: "SentinelAI system overview: service health, latency and error measurements",
    previewCaption: "Captured from real service traffic in the local demo environment.",
    audienceTitle: "For the teams responsible for running services.",
    audiences: [
      { title: "Operations teams", description: "Track open incidents, severity, and current status in one place." },
      { title: "Software teams", description: "Inspect service dependencies and the technical evidence from when a problem began." },
      { title: "System owners", description: "See service health and incident timelines on one screen." },
    ],
    contactTitle: "What does your team need to monitor?", contactLink: "Talk to the team",
    copyright: "All rights reserved.",
  },
} as const;
const t = computed(() => translations[props.locale]);

// The dashboard capture is a real screenshot the author places in public/landing.
// Until it exists the frame stays empty rather than showing invented numbers.
const previewAvailable = ref(true);
// Bound as a string so Vite serves it from public/ at runtime instead of bundling it.
const previewSrc = "/landing/dashboard-preview.png";
const markSrc = "/sentinelai-mark.svg";

const menuOpen = ref(false);
const menuRoot = ref<HTMLElement | null>(null);
const menuButton = ref<HTMLButtonElement | null>(null);
const menuPanel = ref<HTMLElement | null>(null);

async function toggleMenu() {
  menuOpen.value = !menuOpen.value;
  if (menuOpen.value) {
    await nextTick();
    menuPanel.value?.querySelector<HTMLElement>("a, button")?.focus();
  }
}
function closeMenu(returnFocus = false) {
  if (!menuOpen.value) return;
  menuOpen.value = false;
  if (returnFocus) menuButton.value?.focus();
}
function onKeyDown(event: KeyboardEvent) {
  if (event.key === "Escape") closeMenu(true);
}
function onPointerDown(event: PointerEvent) {
  if (menuRoot.value && !menuRoot.value.contains(event.target as Node)) closeMenu();
}
const desktopQuery = window.matchMedia("(min-width: 768px)");
function onViewportChange(event: MediaQueryListEvent) {
  if (event.matches) closeMenu();
}
onMounted(() => {
  document.addEventListener("keydown", onKeyDown);
  document.addEventListener("pointerdown", onPointerDown);
  desktopQuery.addEventListener("change", onViewportChange);
});
onBeforeUnmount(() => {
  document.removeEventListener("keydown", onKeyDown);
  document.removeEventListener("pointerdown", onPointerDown);
  desktopQuery.removeEventListener("change", onViewportChange);
});

const focusRing = "focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-focus";
const container = "mx-auto w-[calc(100%-36px)] max-w-[1336px] sm:w-[calc(100%-72px)]";
const sectionTitle = "font-serif text-[clamp(36px,4vw,56px)] leading-[1.12] font-medium tracking-[-.035em] text-heading";
</script>

<template>
  <div :class="{ dark: theme === 'dark' }" class="min-h-screen bg-surface font-sans text-ink">
    <a class="sr-only focus:not-sr-only focus:absolute focus:top-0 focus:left-5 focus:z-50 focus:rounded-b-lg focus:bg-card focus:px-5 focus:py-3" href="#main-content">{{ t.skip }}</a>

    <header ref="menuRoot" class="relative z-40 bg-surface">
      <div :class="container" class="flex min-h-[76px] items-center gap-3 md:min-h-[84px] md:gap-5">
        <a :class="focusRing" class="mr-auto inline-flex items-center gap-2.5 text-[26px] leading-none font-extrabold tracking-[-.06em] text-heading md:text-[29px]" href="/" :aria-label="t.home"><img :src="markSrc" class="size-9 shrink-0" alt="" /><span>sentinel<span class="text-accent">AI</span></span></a>

        <nav class="hidden items-center gap-8 text-sm font-semibold text-muted md:flex" :aria-label="t.sections">
          <a :class="focusRing" class="hover:text-link" href="#nasil-calisir">{{ t.howNav }}</a>
          <a :class="focusRing" class="hover:text-link" href="#panel">{{ t.previewNav }}</a>
          <a :class="focusRing" class="hover:text-link" href="#kimler-icin">{{ t.audienceNav }}</a>
        </nav>
        <div class="hidden items-center gap-3 md:flex">
          <ThemeToggle :theme="theme" :locale="locale" @toggle="emit('toggle-theme')" />
          <LanguageMenu :locale="locale" @change="emit('change-locale', $event)" />
          <a :class="focusRing" class="inline-flex min-h-[43px] items-center gap-3 rounded-lg border border-heading px-4 text-sm font-bold text-heading hover:bg-heading hover:text-surface" href="/login">{{ t.login }} <span class="text-lg font-normal" aria-hidden="true">↗</span></a>
          <a :class="focusRing" class="hidden min-h-[43px] items-center rounded-lg bg-primary px-4 text-sm font-bold text-on-primary hover:bg-primary-hover lg:inline-flex" href="/contact">{{ t.access }}</a>
        </div>

        <button ref="menuButton" type="button" :class="focusRing" class="grid size-11 place-items-center rounded-lg border border-control-line bg-control text-heading hover:bg-control-hover md:hidden" :aria-expanded="menuOpen" aria-controls="landing-mobile-menu" :aria-label="menuOpen ? t.menuClose : t.menuOpen" @click="toggleMenu">
          <svg v-if="!menuOpen" class="size-5" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16" /></svg>
          <svg v-else class="size-5" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m6 6 12 12M18 6 6 18" /></svg>
        </button>
      </div>

      <div v-if="menuOpen" id="landing-mobile-menu" ref="menuPanel" class="absolute inset-x-0 top-full border-y border-line bg-card shadow-[0_18px_36px_rgba(13,30,50,.16)] md:hidden">
        <div :class="container" class="grid gap-1 py-4">
          <nav class="grid" :aria-label="t.sections">
            <a :class="focusRing" class="rounded-md px-2 py-3 text-base font-semibold text-heading hover:bg-control-hover" href="#nasil-calisir" @click="closeMenu()">{{ t.howNav }}</a>
            <a :class="focusRing" class="rounded-md px-2 py-3 text-base font-semibold text-heading hover:bg-control-hover" href="#panel" @click="closeMenu()">{{ t.previewNav }}</a>
            <a :class="focusRing" class="rounded-md px-2 py-3 text-base font-semibold text-heading hover:bg-control-hover" href="#kimler-icin" @click="closeMenu()">{{ t.audienceNav }}</a>
          </nav>
          <div class="mt-2 flex items-center gap-3 border-t border-line pt-4">
            <ThemeToggle :theme="theme" :locale="locale" @toggle="emit('toggle-theme')" />
            <LanguageMenu :locale="locale" @change="emit('change-locale', $event)" />
          </div>
          <div class="mt-3 grid gap-2">
            <a :class="focusRing" class="inline-flex min-h-12 items-center justify-center gap-3 rounded-lg border border-heading text-sm font-bold text-heading" href="/login">{{ t.login }} <span aria-hidden="true">↗</span></a>
            <a :class="focusRing" class="inline-flex min-h-12 items-center justify-center rounded-lg bg-primary text-sm font-bold text-on-primary" href="/contact">{{ t.access }}</a>
          </div>
        </div>
      </div>
    </header>

    <main id="main-content">
      <section class="landing-hero" aria-labelledby="landing-title">
        <div class="landing-hero-shapes" aria-hidden="true"><span></span><span></span><span></span><span></span></div>
        <div :class="container" class="relative z-10 grid items-center gap-8 pt-10 pb-14 lg:grid-cols-[.98fr_1.02fr] lg:gap-16 lg:py-20">
          <div>
            <h1 id="landing-title" class="max-w-[700px] font-serif text-[clamp(40px,5vw,76px)] leading-[1.06] font-medium tracking-[-.04em] text-heading">{{ t.heroBefore }} <em class="font-normal text-accent">{{ t.heroEmphasis }}</em> {{ t.heroAfter }}</h1>
            <p class="mt-6 max-w-[580px] text-base leading-[1.75] text-muted sm:text-lg">{{ t.heroBody }}</p>
            <div class="mt-8 flex flex-wrap items-center gap-x-7 gap-y-5">
              <a :class="focusRing" class="inline-flex min-h-[54px] items-center gap-7 rounded-lg bg-primary px-6 text-sm font-bold text-on-primary shadow-lg shadow-[#1c385b]/15 hover:bg-primary-hover" href="/contact">{{ t.access }} <span class="text-lg font-normal" aria-hidden="true">↗</span></a>
              <a :class="focusRing" class="inline-flex items-center gap-3 border-b border-control-line pb-1 text-sm font-bold text-link hover:text-heading" href="#nasil-calisir">{{ t.learn }} <span class="text-lg font-normal" aria-hidden="true">↓</span></a>
            </div>
          </div>

          <div class="min-w-0 w-full"><LandingPreview :locale="locale" /></div>
        </div>
      </section>

      <section id="nasil-calisir" class="scroll-mt-4 bg-surface py-20 lg:py-28" aria-labelledby="how-title">
        <div :class="container">
          <div class="max-w-[680px]">
            <h2 id="how-title" :class="sectionTitle">{{ t.howTitle }}</h2>
            <p class="mt-5 max-w-[540px] text-base leading-relaxed text-muted">{{ t.howBody }}</p>
          </div>
          <ol class="mt-14 grid gap-5 md:grid-cols-3">
            <li v-for="(step, index) in t.steps" :key="index" class="relative rounded-xl border border-line bg-card p-8 shadow-sm">
              <span class="absolute top-8 right-8 text-sm font-bold text-muted" aria-hidden="true">0{{ index + 1 }}</span>
              <h3 class="mt-9 text-[22px] font-bold tracking-tight text-heading">{{ step.title }}</h3>
              <p class="mt-3 text-sm leading-[1.7] text-muted">{{ step.description }}</p>
            </li>
          </ol>
        </div>
      </section>

      <section id="panel" class="scroll-mt-4 bg-band py-20 text-band-ink lg:py-26" aria-labelledby="feature-title">
        <div :class="container" class="grid items-center gap-14 lg:grid-cols-[.85fr_1.15fr] lg:gap-20">
          <div>
            <h2 id="feature-title" class="font-serif text-[clamp(36px,4vw,56px)] leading-[1.12] font-medium tracking-[-.035em] text-band-ink">{{ t.featureTitle }}</h2>
            <p class="mt-6 max-w-[610px] text-base leading-[1.75] text-band-muted">{{ t.featureBody }}</p>
            <ul class="mt-8 border-t border-band-line">
              <li v-for="(item, index) in t.featureItems" :key="item.title" class="grid grid-cols-[52px_1fr] gap-x-2 border-b border-band-line py-5">
                <span class="row-span-2 pt-1 text-xs text-band-muted" aria-hidden="true">0{{ index + 1 }} /</span>
                <strong class="text-lg text-band-ink">{{ item.title }}</strong>
                <span class="mt-1 text-sm leading-relaxed text-band-muted">{{ item.description }}</span>
              </li>
            </ul>
            <a :class="focusRing" class="mt-8 inline-flex items-center gap-3 border-b border-band-muted pb-1 text-sm font-bold text-band-ink" href="/login">{{ t.featureLink }} <span aria-hidden="true">↗</span></a>
          </div>

          <figure class="min-w-0">
            <div class="overflow-hidden rounded-xl border border-band-line bg-[#0e1a2b] shadow-[0_30px_60px_rgba(0,0,0,.35)]">
              <div class="flex h-8 items-center gap-1.5 border-b border-band-line px-3" aria-hidden="true"><span class="size-2.5 rounded-full bg-band-line"></span><span class="size-2.5 rounded-full bg-band-line"></span><span class="size-2.5 rounded-full bg-band-line"></span></div>
              <img v-if="previewAvailable" :src="previewSrc" :alt="t.previewAlt" class="block h-auto w-full" loading="lazy" decoding="async" @error="previewAvailable = false" />
              <div v-else class="grid aspect-[16/10] grid-cols-4 grid-rows-[auto_1fr_1fr] gap-3 p-5" aria-hidden="true">
                <span class="col-span-4 h-6 w-1/3 rounded bg-band-line/60"></span>
                <span v-for="n in 4" :key="n" class="rounded-lg bg-band-line/40"></span>
                <span class="col-span-2 rounded-lg bg-band-line/30"></span><span class="col-span-2 rounded-lg bg-band-line/30"></span>
              </div>
            </div>
            <figcaption v-if="previewAvailable" class="mt-3 text-xs text-band-muted">{{ t.previewCaption }}</figcaption>
          </figure>
        </div>
      </section>

      <section id="kimler-icin" class="scroll-mt-4 bg-surface-alt py-20 lg:py-28" aria-labelledby="audience-title">
        <div :class="container">
          <h2 id="audience-title" :class="sectionTitle" class="max-w-[690px]">{{ t.audienceTitle }}</h2>
          <div class="mt-14 grid gap-4 md:grid-cols-3">
            <article v-for="audience in t.audiences" :key="audience.title" class="min-h-[200px] border-t-2 border-accent bg-card p-7">
              <h3 class="mt-6 text-xl font-bold text-heading">{{ audience.title }}</h3>
              <p class="mt-2 text-sm leading-relaxed text-muted">{{ audience.description }}</p>
            </article>
          </div>
          <div class="mt-12 flex flex-wrap items-center justify-between gap-6 border-t border-line pt-8">
            <p class="font-serif text-[clamp(24px,2.4vw,32px)] font-medium tracking-[-.02em] text-heading">{{ t.contactTitle }}</p>
            <a :class="focusRing" class="inline-flex min-h-[50px] items-center gap-4 rounded-lg bg-primary px-6 text-sm font-bold text-on-primary hover:bg-primary-hover" href="/contact">{{ t.contactLink }} <span aria-hidden="true">↗</span></a>
          </div>
        </div>
      </section>
    </main>

    <footer class="bg-band px-5 py-5 text-center text-sm text-band-muted">
      <p>© {{ year }} SentinelAI. {{ t.copyright }}</p>
    </footer>
  </div>
</template>
