<script setup lang="ts">
import { computed } from "vue";
import ThemeToggle from "./ThemeToggle.vue";
import LandingPreview from "./LandingPreview.vue";
import LanguageMenu from "./LanguageMenu.vue";

const props = defineProps<{ locale: "tr" | "en"; theme: "light" | "dark" }>();
const emit = defineEmits<{ "change-locale": [locale: "tr" | "en"]; "toggle-theme": [] }>();
const year = new Date().getFullYear();
const translations = {
  tr: {
    skip: "İçeriğe geç", howNav: "Nasıl çalışır?", audienceNav: "Kimler için?", login: "Giriş yap", free: "Ücretsiz başlayın",
    heroBefore: "Bir serviste sorun olduğunda,", heroEmphasis: "ne değiştiğini", heroAfter: "görün.",
    heroBody: "SentinelAI servis ölçümlerini ve ilişkili olayları bir araya getirir. Hangi servisin etkilendiğini, neyin değiştiğini ve hangi kanıtı incelemeniz gerektiğini tek akışta gösterir.",
    learn: "Nasıl çalıştığını gör",
    howTitle: "Ölçümleri olaylarla birlikte inceleyin.", howBody: "Ham sayılara bakıp sorunu tahmin etmek yerine, ilgili sinyalleri sırayla inceleyin.",
    steps: [
      { title: "Servisleri izleyin", description: "Yanıt süresi, hata oranı, işlemci, veritabanı ve kuyruk ölçümlerini servis bağlamında görün." },
      { title: "İlişkili olayları bulun", description: "Yakın zamanda ve bağımlı servislerde oluşan anomali kararlarını tek olay altında takip edin." },
      { title: "Kanıtlarla ilerleyin", description: "İlgili metrik, log ve trace kayıtlarını inceleyin. Yapay zekâ önerisini incelemeye başlangıç olarak kullanın." },
    ],
    featureTitle: "Bir olayda neler olduğunu görün.", featureBody: "Olay sayfasında etkilenen servisleri, zaman çizelgesini ve kararın dayandığı ölçümleri birlikte takip edin. Olası neden ve sonraki adım önerilerini incelemeye başlarken kullanın. Karar vermeden önce kanıtları siz de kontrol edin.", featureLink: "Olay ekranına giriş yap",
    featureItems: [
      { title: "Etkiyi görün", description: "Hangi servisin ne zaman etkilendiğini belirleyin." },
      { title: "Kanıtı karşılaştırın", description: "Metrik, log ve trace sinyallerini aynı zaman aralığında değerlendirin." },
      { title: "Sonraki adımı seçin", description: "Önerilen kontrolleri ekibinizin gözlemleriyle doğrulayın." },
    ],
    audienceTitle: "Servislerin çalışmasından sorumlu ekipler için.",
    audiences: [
      { title: "Operasyon ekipleri", description: "Açık olayları, önem düzeyini ve son durumu tek yerden takip edin." },
      { title: "Yazılım ekipleri", description: "Servis bağımlılıklarını ve sorunun başladığı dönemdeki teknik kanıtları inceleyin." },
      { title: "Sistem sorumluları", description: "Servis sağlığını izleyin, tekrar eden sorunları ve müdahale geçmişini görün." },
    ],
    copyright: "Tüm hakları saklıdır.",
    interestTitle: "Ekibiniz neyi izlemek istiyor?", interestLink: "Ekiple görüş",
    interests: [
      { id: "monitoring", title: "Servisleri izleme", description: "Servis sağlığını ve ölçümleri tek ekranda takip etmek isteyen ekipler için." },
      { id: "incidents", title: "Olayları birleştirme", description: "İlişkili alarmları aynı olayda görmek ve etkiyi anlamak isteyen ekipler için." },
      { id: "root_cause", title: "Nedeni inceleme", description: "Metrik, log ve trace kanıtlarını birlikte değerlendirmek isteyen ekipler için." },
    ],
  },
  en: {
    skip: "Skip to content", howNav: "How it works", audienceNav: "Who it's for", login: "Sign in", free: "Start free",
    heroBefore: "When a service has a problem,", heroEmphasis: "see what", heroAfter: "changed.",
    heroBody: "SentinelAI brings service metrics and related incidents together. See which service is affected, what changed, and which evidence deserves a closer look.",
    learn: "See how it works",
    howTitle: "Review metrics alongside incidents.", howBody: "Follow the related signals instead of guessing from raw numbers.",
    steps: [
      { title: "Watch your services", description: "See latency, errors, CPU, database, and queue measurements in service context." },
      { title: "Find related incidents", description: "Track anomaly decisions from nearby times and dependent services in one incident." },
      { title: "Follow the evidence", description: "Review relevant metrics, logs, and traces. Use AI suggestions as a starting point for investigation." },
    ],
    featureTitle: "See what happened in an incident.", featureBody: "Follow affected services, the timeline, and the measurements behind a decision on one incident page. Use suggested causes and next steps to start your investigation. Check the evidence before you act.", featureLink: "Sign in to view incidents",
    featureItems: [
      { title: "See the impact", description: "Identify which service was affected and when." },
      { title: "Compare the evidence", description: "Review metrics, logs, and traces from the same time period." },
      { title: "Choose the next step", description: "Verify suggested checks against your team's observations." },
    ],
    audienceTitle: "For the teams responsible for running services.",
    audiences: [
      { title: "Operations teams", description: "Track open incidents, severity, and current status in one place." },
      { title: "Software teams", description: "Inspect service dependencies and the technical evidence from when a problem began." },
      { title: "System owners", description: "Watch service health and review recurring issues and response history." },
    ],
    copyright: "All rights reserved.",
    interestTitle: "What does your team need to monitor?", interestLink: "Talk to the team",
    interests: [
      { id: "monitoring", title: "Monitor services", description: "For teams that need service health and measurements in one view." },
      { id: "incidents", title: "Connect incidents", description: "For teams that want related alerts in one incident and a clear view of impact." },
      { id: "root_cause", title: "Investigate the cause", description: "For teams reviewing metrics, logs, and traces together." },
    ],
  },
} as const;
const t = computed(() => translations[props.locale]);
</script>

<template>
  <div :class="{ dark: theme === 'dark' }" class="min-h-screen bg-[#f8fafc] font-sans text-[#1a2838] dark:bg-[#0b1422] dark:text-[#f3f7fd]">
    <a class="sr-only focus:not-sr-only focus:absolute focus:top-0 focus:left-5 focus:z-50 focus:rounded-b-lg focus:bg-white focus:px-5 focus:py-3" href="#main-content">{{ t.skip }}</a>
    <header class="bg-[#f8fafc] dark:bg-[#0b1422]">
      <div class="mx-auto flex min-h-[84px] w-[calc(100%-36px)] max-w-[1336px] flex-wrap items-center justify-between gap-3 py-3 sm:w-[calc(100%-72px)] sm:gap-5">
        <a class="inline-flex items-center gap-2.5 text-[29px] leading-none font-extrabold tracking-[-.075em] text-[#17324d] dark:text-[#f3f7fd] focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-amber-400" href="/" :aria-label="locale === 'tr' ? 'SentinelAI ana sayfa' : 'SentinelAI home'"><img :src="'/sentinelai-mark.svg'" class="h-9 w-9 shrink-0" alt="" /> <span>sentinel<span class="text-[#30527b] dark:text-[#94b3da]">AI</span></span></a>
        <nav class="ml-auto hidden items-center gap-9 text-sm font-semibold text-[#414c59] dark:text-[#b8bfc7] md:flex" :aria-label="locale === 'tr' ? 'Sayfa bölümleri' : 'Page sections'"><a class="hover:text-[#1e4c84] focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-amber-400" href="#nasil-calisir">{{ t.howNav }}</a><a class="hover:text-[#1e4c84] focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-amber-400" href="#kimler-icin">{{ t.audienceNav }}</a></nav>
        <ThemeToggle :theme="theme" :locale="locale" @toggle="emit('toggle-theme')" />
        <LanguageMenu :locale="locale" @change="emit('change-locale', $event)" />
        <a class="ml-auto inline-flex min-h-[43px] items-center gap-3 rounded-lg border border-[#1d3553] px-4 text-sm font-bold text-[#1a2838] dark:border-[#6a7889] dark:text-[#f3f7fd] hover:bg-[#1e3550] hover:text-white focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-amber-400 sm:ml-0" href="/login">{{ t.login }} <span class="text-lg font-normal" aria-hidden="true">↗</span></a><a class="hidden min-h-[43px] items-center rounded-lg bg-[#2463a6] px-4 text-sm font-bold text-white dark:bg-[#adc4df] dark:text-[#121922] hover:bg-[#153358] focus-visible:outline-3 focus-visible:outline-amber-400 sm:inline-flex" href="/contact">{{ t.free }}</a>
      </div>
    </header>

    <main id="main-content">
      <section class="landing-hero" aria-labelledby="landing-title">
        <div class="landing-hero-shapes" aria-hidden="true"><span></span><span></span><span></span><span></span></div>
        <div class="relative z-10 mx-auto grid w-[calc(100%-36px)] max-w-[1336px] items-center gap-12 py-16 sm:w-[calc(100%-72px)] lg:grid-cols-[.98fr_1.02fr] lg:gap-16 lg:py-20">
          <div>
            <h1 id="landing-title" class="max-w-[700px] font-serif text-[clamp(42px,5vw,76px)] leading-[1.07] font-normal tracking-[-.065em] text-[#17324d] dark:text-[#f3f7fd]">{{ t.heroBefore }} <em class="text-[#345782] dark:text-[#a3bcdb]">{{ t.heroEmphasis }}</em> {{ t.heroAfter }}</h1>
            <p class="mt-7 max-w-[580px] text-base leading-[1.75] text-[#4f5864] dark:text-[#bfc6ce] sm:text-lg">{{ t.heroBody }}</p>
            <div class="mt-9 flex flex-wrap items-center gap-7"><a class="inline-flex min-h-[54px] items-center gap-7 rounded-lg bg-[#2463a6] px-6 text-sm font-bold text-white dark:bg-[#adc4df] dark:text-[#121922] shadow-lg shadow-[#1c385b]/15 hover:bg-[#153358] focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-amber-400" href="/contact">{{ t.free }} <span class="text-lg font-normal" aria-hidden="true">↗</span></a><a class="inline-flex items-center gap-3 border-b border-[#6d849f] pb-1 text-sm font-bold text-[#1f3c60] dark:border-[#7b8da3] dark:text-[#d0d9e5] hover:text-[#194880] focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-amber-400" href="#nasil-calisir">{{ t.learn }} <span class="text-lg font-normal" aria-hidden="true">↓</span></a></div>
          </div>

          <div class="min-w-0 w-full"><LandingPreview :locale="locale" /></div>
        </div>
      </section>

      <section id="nasil-calisir" class="bg-[#f8fafc] py-20 dark:bg-[#0b1422] lg:py-28" aria-labelledby="how-title"><div class="mx-auto w-[calc(100%-36px)] max-w-[1336px] sm:w-[calc(100%-72px)]"><div class="max-w-[680px]"><h2 id="how-title" class="font-serif text-[clamp(38px,4vw,56px)] leading-[1.12] tracking-[-.055em]">{{ t.howTitle }}</h2><p class="mt-5 max-w-[540px] text-base leading-relaxed text-[#737d89] dark:text-[#a7aeb7]">{{ t.howBody }}</p></div><div class="mt-14 grid gap-5 md:grid-cols-3"><article v-for="(step, index) in t.steps" :key="index" class="relative rounded-xl border border-[#dbdfe5] bg-white p-8 shadow-sm dark:border-[#323a44] dark:bg-[#18263a]"><span class="absolute top-8 right-8 text-sm font-bold text-[#b7bfc8] dark:text-[#939da9]">0{{ index + 1 }}</span><h3 class="mt-9 text-[22px] font-bold tracking-tight text-[#17324d] dark:text-[#f3f7fd]">{{ step.title }}</h3><p class="mt-3 text-sm leading-[1.7] text-[#737d89] dark:text-[#a7aeb7]">{{ step.description }}</p></article></div></div></section>

      <section class="bg-[#19283b] py-20 text-[#f3f7fd] lg:py-26" aria-labelledby="feature-title"><div class="mx-auto grid w-[calc(100%-36px)] max-w-[1336px] items-center gap-14 sm:w-[calc(100%-72px)] lg:grid-cols-2 lg:gap-28"><div><h2 id="feature-title" class="font-serif text-[clamp(38px,4vw,56px)] leading-[1.12] tracking-[-.055em] text-white">{{ t.featureTitle }}</h2><p class="mt-6 max-w-[610px] text-base leading-[1.75] text-[#c5ccd5]">{{ t.featureBody }}</p><a class="mt-8 inline-flex items-center gap-3 border-b border-[#8096b1] pb-1 text-sm font-bold text-[#e6ebf2] focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-amber-400" href="/login">{{ t.featureLink }} <span aria-hidden="true">↗</span></a></div><div class="border-t border-[#5d6876]"><div v-for="(item, index) in t.featureItems" :key="item.title" class="grid grid-cols-[65px_1fr] gap-x-2 border-b border-[#5d6876] py-6"><span class="row-span-2 text-xs text-[#91a8c4]">0{{ index + 1 }} /</span><strong class="text-lg text-white">{{ item.title }}</strong><p class="mt-1 text-sm leading-relaxed text-[#bbc3cd]">{{ item.description }}</p></div></div></div></section>

      <section id="kimler-icin" class="bg-[#f1f5fb] py-20 dark:bg-[#101a2a] lg:py-28" aria-labelledby="audience-title"><div class="mx-auto w-[calc(100%-36px)] max-w-[1336px] sm:w-[calc(100%-72px)]"><h2 id="audience-title" class="max-w-[690px] font-serif text-[clamp(38px,4vw,56px)] leading-[1.12] tracking-[-.055em]">{{ t.audienceTitle }}</h2><div class="mt-14 grid gap-4 md:grid-cols-3"><article v-for="audience in t.audiences" :key="audience.title" class="min-h-[215px] border-t-2 border-[#284870] bg-white p-7 dark:border-[#94b3da] dark:bg-[#18263a]"><h3 class="mt-8 text-xl font-bold text-[#17324d] dark:text-[#f3f7fd]">{{ audience.title }}</h3><p class="mt-2 text-sm leading-relaxed text-[#656e79] dark:text-[#bdcadd]">{{ audience.description }}</p></article></div></div></section>

      <section class="bg-[#f8fafc] pt-20 pb-8 dark:bg-[#0b1422] lg:pt-28 lg:pb-10" aria-labelledby="interest-title"><div class="mx-auto w-[calc(100%-36px)] max-w-[1336px] sm:w-[calc(100%-72px)]"><h2 id="interest-title" class="max-w-[700px] font-serif text-[clamp(38px,4vw,56px)] leading-[1.12] tracking-[-.055em]">{{ t.interestTitle }}</h2><div class="mt-12 grid gap-4 md:grid-cols-3"><article v-for="interest in t.interests" :key="interest.id" class="flex min-h-[270px] flex-col border border-[#dbdfe5] bg-white p-7 dark:border-[#424b57] dark:bg-[#18263a]"><h3 class="text-2xl font-bold tracking-tight">{{ interest.title }}</h3><p class="mt-4 flex-1 text-sm leading-[1.7] text-[#656e79] dark:text-[#bdcadd]">{{ interest.description }}</p><a class="mt-8 inline-flex w-fit items-center gap-2 border-b border-[#6d849f] pb-1 text-sm font-bold text-[#1f3c60] dark:border-[#7b8da3] dark:text-[#d0d9e5] hover:text-[#194880] focus-visible:outline-3 focus-visible:outline-amber-400" :href="`/contact?interest=${interest.id}`">{{ t.interestLink }} <span aria-hidden="true">↗</span></a></article></div></div></section>

    </main>

    <footer class="bg-[#1b2d44] px-5 py-5 text-center text-sm text-[#dde3ea]">
      <p>© {{ year }} SentinelAI. {{ t.copyright }}</p>
    </footer>
  </div>
</template>
