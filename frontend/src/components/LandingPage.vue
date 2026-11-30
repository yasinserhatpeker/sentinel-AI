<script setup lang="ts">
import { computed } from "vue";
import ThemeToggle from "./ThemeToggle.vue";

const props = defineProps<{ locale: "tr" | "en"; theme: "light" | "dark" }>();
const emit = defineEmits<{ "change-locale": [locale: "tr" | "en"]; "toggle-theme": [] }>();
const translations = {
  tr: {
    skip: "İçeriğe geç", howNav: "Nasıl çalışır?", audienceNav: "Kimler için?", login: "Giriş yap", free: "Ücretsiz başlayın",
    heroBefore: "Bir sorun çıktığında,", heroEmphasis: "nereden başlayacağınızı", heroAfter: "bilin.",
    heroBody: "SentinelAI servis ölçümlerini ve ilişkili olayları bir araya getirir. Hangi servisin etkilendiğini, neyin değiştiğini ve hangi kanıtı incelemeniz gerektiğini tek akışta gösterir.",
    learn: "Nasıl çalıştığını gör",
    previewLabel: "Temsili olay inceleme ekranı: inventory-api servisinde gecikme artışı, ilişkili servisler ve incelenecek kanıtlar",
    previewExample: "Örnek ekran", previewOverview: "Genel durum", previewServices: "Servisler", previewIncidents: "Olaylar", previewReview: "Olay inceleme", previewRelated: "İLİŞKİLİ OLAY", previewTitle: "Yanıt süresi yükseldi", previewStatus: "İncelenmeli", previewSummary: "inventory-api ile ilişkili ölçümlerde aynı zaman aralığında değişim görüldü.", previewAffected: "ETKİLENEN SERVİS", previewServiceEffect: "Yanıt süresi arttı", previewSignal: "İLİŞKİLİ SİNYAL", previewDatabase: "Veritabanı gecikmesi", previewSamePeriod: "Aynı dönemde yükseldi", previewAdvice: "İnceleme önerisi", previewAdviceBody: "Önce yavaş sorguları ve aynı dönemdeki servis kayıtlarını karşılaştırın.",
    intro: "Ölçümler ayrı yerde, alarmlar ayrı yerde olduğunda inceleme uzar.", introStrong: "SentinelAI bu parçaları aynı olayda buluşturur.",
    howKicker: "NASIL ÇALIŞIR?", howTitle: "Ölçümden incelemeye, tek bir çalışma akışı.", howBody: "Ham sayılara bakıp sorunu tahmin etmek yerine, ilgili sinyalleri sırayla inceleyin.",
    steps: [
      { title: "Servisleri izleyin", description: "Yanıt süresi, hata oranı, işlemci, veritabanı ve kuyruk ölçümlerini servis bağlamında görün." },
      { title: "İlişkili olayları bulun", description: "Yakın zamanda ve bağımlı servislerde oluşan anomali kararlarını tek olay altında takip edin." },
      { title: "Kanıtlarla ilerleyin", description: "İlgili metrik, log ve trace kayıtlarını inceleyin. Yapay zekâ önerisini incelemeye başlangıç olarak kullanın." },
    ],
    featureKicker: "OLAY İNCELEME", featureTitle: "Bir alarmdan fazlasını görün.", featureBody: "Olay sayfasında etkilenen servisleri, zaman çizelgesini ve kararın dayandığı ölçümleri birlikte takip edin. Yapay zekâ destekli olası neden ve sonraki adım önerileri incelemeyi yönlendirmek içindir; kesin teşhis yerine geçmez.", featureLink: "Olay ekranına giriş yap",
    featureItems: [
      { title: "Etkiyi görün", description: "Hangi servisin ne zaman etkilendiğini belirleyin." },
      { title: "Kanıtı karşılaştırın", description: "Metrik, log ve trace sinyallerini aynı zaman aralığında değerlendirin." },
      { title: "Sonraki adımı seçin", description: "Önerilen kontrolleri ekibinizin gözlemleriyle doğrulayın." },
    ],
    audienceKicker: "KİMLER İÇİN?", audienceTitle: "Servislerin çalışmasından sorumlu ekipler için.",
    audiences: [
      { symbol: "↗", title: "Operasyon ekipleri", description: "Açık olayları, önem düzeyini ve son durumu tek yerden takip edin." },
      { symbol: "⌁", title: "Yazılım ekipleri", description: "Servis bağımlılıklarını ve sorunun başladığı dönemdeki teknik kanıtları inceleyin." },
      { symbol: "◷", title: "Sistem sorumluları", description: "Servis sağlığını izleyin, tekrar eden sorunları ve müdahale geçmişini görün." },
    ],
    closeTitle: "Bir sonraki olayda nereden başlayacağınız belli olsun.", footer: "Mikroservisleri izleyin. Olayları kanıtlarla inceleyin.", language: "Dil",
    interestKicker: "NEREDEN BAŞLAYALIM?", interestTitle: "Ekibinizin ihtiyacına göre konuşalım.", interestLink: "Ekiple görüş",
    interests: [
      { id: "monitoring", title: "Servisleri izleme", description: "Servis sağlığını ve ölçümleri tek ekranda takip etmek isteyen ekipler için." },
      { id: "incidents", title: "Olayları birleştirme", description: "İlişkili alarmları aynı olayda görmek ve etkiyi anlamak isteyen ekipler için." },
      { id: "root_cause", title: "Nedeni inceleme", description: "Metrik, log ve trace kanıtlarını birlikte değerlendirmek isteyen ekipler için." },
    ],
  },
  en: {
    skip: "Skip to content", howNav: "How it works", audienceNav: "Who it's for", login: "Sign in", free: "Start free",
    heroBefore: "When something breaks,", heroEmphasis: "know where to", heroAfter: "start.",
    heroBody: "SentinelAI brings service metrics and related incidents together. See which service is affected, what changed, and which evidence deserves a closer look.",
    learn: "See how it works",
    previewLabel: "Illustrative incident view showing increased latency in inventory-api and related evidence",
    previewExample: "Example screen", previewOverview: "Overview", previewServices: "Services", previewIncidents: "Incidents", previewReview: "Incident review", previewRelated: "RELATED INCIDENT", previewTitle: "Response time increased", previewStatus: "Needs review", previewSummary: "Related inventory-api measurements changed in the same time period.", previewAffected: "AFFECTED SERVICE", previewServiceEffect: "Response time increased", previewSignal: "RELATED SIGNAL", previewDatabase: "Database latency", previewSamePeriod: "Increased at the same time", previewAdvice: "Suggested check", previewAdviceBody: "Compare slow queries with service records from the same period.",
    intro: "Investigation takes longer when metrics and alerts live in separate places.", introStrong: "SentinelAI brings them into one incident.",
    howKicker: "HOW IT WORKS", howTitle: "From measurement to investigation in one workflow.", howBody: "Follow the related signals instead of guessing from raw numbers.",
    steps: [
      { title: "Watch your services", description: "See latency, errors, CPU, database, and queue measurements in service context." },
      { title: "Find related incidents", description: "Track anomaly decisions from nearby times and dependent services in one incident." },
      { title: "Follow the evidence", description: "Review relevant metrics, logs, and traces. Use AI suggestions as a starting point for investigation." },
    ],
    featureKicker: "INCIDENT REVIEW", featureTitle: "See more than an alert.", featureBody: "Follow affected services, the timeline, and the measurements behind a decision on one incident page. AI-assisted possible causes and next steps guide investigation; they are not a definitive diagnosis.", featureLink: "Sign in to view incidents",
    featureItems: [
      { title: "See the impact", description: "Identify which service was affected and when." },
      { title: "Compare the evidence", description: "Review metrics, logs, and traces from the same time period." },
      { title: "Choose the next step", description: "Verify suggested checks against your team's observations." },
    ],
    audienceKicker: "WHO IT'S FOR", audienceTitle: "For the teams responsible for running services.",
    audiences: [
      { symbol: "↗", title: "Operations teams", description: "Track open incidents, severity, and current status in one place." },
      { symbol: "⌁", title: "Software teams", description: "Inspect service dependencies and the technical evidence from when a problem began." },
      { symbol: "◷", title: "System owners", description: "Watch service health and review recurring issues and response history." },
    ],
    closeTitle: "Know where to start when the next incident arrives.", footer: "Watch microservices. Investigate incidents with evidence.", language: "Language",
    interestKicker: "WHERE TO START", interestTitle: "Tell us what your team needs.", interestLink: "Talk to the team",
    interests: [
      { id: "monitoring", title: "Monitor services", description: "For teams that need service health and measurements in one view." },
      { id: "incidents", title: "Connect incidents", description: "For teams that want related alerts in one incident and a clear view of impact." },
      { id: "root_cause", title: "Investigate the cause", description: "For teams reviewing metrics, logs, and traces together." },
    ],
  },
} as const;
const t = computed(() => translations[props.locale]);
function changeLocale(event: Event) {
  const value = (event.target as HTMLSelectElement).value;
  if (value === "tr" || value === "en") emit("change-locale", value);
}
</script>

<template>
  <div :class="{ dark: theme === 'dark' }" class="min-h-screen bg-[#fafbf7] font-sans text-[#173b30] dark:bg-[#0b100d] dark:text-[#f1f7ef]">
    <a class="sr-only focus:not-sr-only focus:absolute focus:top-0 focus:left-5 focus:z-50 focus:rounded-b-lg focus:bg-white focus:px-5 focus:py-3" href="#main-content">{{ t.skip }}</a>
    <header class="border-b border-[#dfe9e1] bg-[#fafbf7] dark:border-[#273b2e] dark:bg-[#0b100d]">
      <div class="mx-auto flex min-h-[84px] w-[calc(100%-36px)] max-w-[1336px] items-center justify-between gap-5 sm:w-[calc(100%-72px)]">
        <a class="text-[29px] leading-none font-extrabold tracking-[-.075em] text-[#0f5b43] dark:text-[#f1f7ef] focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-amber-400" href="/" :aria-label="locale === 'tr' ? 'SentinelAI ana sayfa' : 'SentinelAI home'">sentinel<span class="text-[#288361] dark:text-[#8ce2a8]">AI</span></a>
        <nav class="ml-auto hidden items-center gap-9 text-sm font-semibold text-[#3e5c50] dark:text-[#b5cabc] md:flex" :aria-label="locale === 'tr' ? 'Sayfa bölümleri' : 'Page sections'"><a class="hover:text-[#11845a] focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-amber-400" href="#nasil-calisir">{{ t.howNav }}</a><a class="hover:text-[#11845a] focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-amber-400" href="#kimler-icin">{{ t.audienceNav }}</a></nav>
        <ThemeToggle :theme="theme" :locale="locale" @toggle="emit('toggle-theme')" />
        <label class="sr-only" for="landing-locale">{{ t.language }}</label><select id="landing-locale" :value="locale" class="min-h-[43px] rounded-lg border border-[#a9c4b3] bg-white px-3 text-sm font-semibold text-[#173b30] dark:border-[#668d72] dark:bg-[#0b100d] dark:text-[#f1f7ef] focus-visible:outline-3 focus-visible:outline-amber-400" @change="changeLocale"><option value="tr">Türkçe</option><option value="en">English</option></select>
        <a class="inline-flex min-h-[43px] items-center gap-3 rounded-lg border border-[#144f3e] px-4 text-sm font-bold text-[#173b30] dark:border-[#668d72] dark:text-[#f1f7ef] hover:bg-[#164c3b] hover:text-white focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-amber-400" href="/login">{{ t.login }} <span class="text-lg font-normal" aria-hidden="true">↗</span></a><a class="hidden min-h-[43px] items-center rounded-lg bg-[#126a4c] px-4 text-sm font-bold text-white dark:bg-[#a5e7b4] dark:text-[#102418] hover:bg-[#0c543c] focus-visible:outline-3 focus-visible:outline-amber-400 sm:inline-flex" href="/contact">{{ t.free }}</a>
      </div>
    </header>

    <main id="main-content">
      <section class="overflow-hidden border-b border-[#dfe9e1] bg-gradient-to-br from-[#fafbf7] via-[#f3f8f2] to-[#e6f1e9] dark:border-[#273b2e] dark:from-[#0b100d] dark:via-[#101b14] dark:to-[#183525]" aria-labelledby="landing-title">
        <div class="mx-auto grid w-[calc(100%-36px)] max-w-[1336px] items-center gap-12 py-16 sm:w-[calc(100%-72px)] lg:min-h-[680px] lg:grid-cols-[.98fr_1.02fr] lg:gap-16 lg:py-20">
          <div>
            <h1 id="landing-title" class="max-w-[700px] font-serif text-[clamp(42px,5vw,76px)] leading-[1.07] font-normal tracking-[-.065em] text-[#0f5b43] dark:text-[#f1f7ef]">{{ t.heroBefore }} <em class="text-[#2c8a61] dark:text-[#9ae4ad]">{{ t.heroEmphasis }}</em> {{ t.heroAfter }}</h1>
            <p class="mt-7 max-w-[580px] text-base leading-[1.75] text-[#4d6659] dark:text-[#bdd0c1] sm:text-lg">{{ t.heroBody }}</p>
            <div class="mt-9 flex flex-wrap items-center gap-7"><a class="inline-flex min-h-[54px] items-center gap-7 rounded-lg bg-[#126a4c] px-6 text-sm font-bold text-white dark:bg-[#a5e7b4] dark:text-[#102418] shadow-lg shadow-[#135740]/15 hover:bg-[#0c543c] focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-amber-400" href="/contact">{{ t.free }} <span class="text-lg font-normal" aria-hidden="true">↗</span></a><a class="inline-flex items-center gap-3 border-b border-[#68a48a] pb-1 text-sm font-bold text-[#155d45] dark:border-[#76a887] dark:text-[#cce9d3] hover:text-[#0c8153] focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-amber-400" href="#nasil-calisir">{{ t.learn }} <span class="text-lg font-normal" aria-hidden="true">↓</span></a></div>
          </div>

          <div class="min-w-0">
            <div class="overflow-hidden rounded-[14px] border border-[#b8d0c1] bg-[#f7faf7] dark:border-[#789782] shadow-[0_30px_65px_rgba(13,54,40,.16)] lg:rotate-1" role="img" :aria-label="t.previewLabel">
              <div class="flex h-12 items-center justify-between border-b border-[#dce8de] bg-[#f6f9f5] px-4"><div class="flex items-center gap-2 text-[11px] font-bold text-[#245642]"><span class="size-2 rounded-full bg-[#279869]"></span> SentinelAI <span class="mx-1 h-3 w-px bg-[#c5d8ca]"></span> {{ t.previewIncidents }}</div><span class="rounded-full border border-[#d4e5d8] px-2 py-1 text-[10px] font-bold text-[#567361]">{{ t.previewExample }}</span></div>
              <div class="grid min-h-[385px] grid-cols-1 sm:grid-cols-[105px_1fr]"><div class="hidden flex-col gap-1 border-r border-[#e1eae2] bg-[#fbfcfa] p-3 text-[10px] text-[#799082] sm:flex"><span class="rounded px-2 py-2">{{ t.previewOverview }}</span><span class="rounded px-2 py-2">{{ t.previewServices }}</span><strong class="rounded bg-[#e0f0e5] px-2 py-2 text-[#206c4c]">{{ t.previewIncidents }}</strong></div>
                <div class="min-w-0 p-5 sm:p-6"><p class="text-[10px] font-semibold text-[#829388]">{{ t.previewReview }} <span class="mx-1 text-[#b2c4b5]">/</span> inventory-api</p><div class="mt-6 flex flex-wrap items-center justify-between gap-2"><div><p class="text-[9px] font-extrabold tracking-[.13em] text-[#428264]">{{ t.previewRelated }}</p><h2 class="mt-1 text-[clamp(19px,2vw,24px)] font-bold tracking-[-.04em] text-[#1c4536]">{{ t.previewTitle }}</h2></div><span class="rounded-full bg-[#fbefd7] px-3 py-2 text-[10px] font-extrabold text-[#8c5c18]">{{ t.previewStatus }}</span></div><p class="mt-3 text-[11px] leading-relaxed text-[#677c6f]">{{ t.previewSummary }}</p>
                  <div class="mt-6 grid grid-cols-2 gap-2"><div class="grid gap-2 rounded-lg border border-[#dce8df] bg-white p-3"><span class="text-[9px] font-bold tracking-wider text-[#8ba095]">{{ t.previewAffected }}</span><strong class="text-xs text-[#244b3a]">inventory-api</strong><small class="text-[10px] text-[#7e9285]">{{ t.previewServiceEffect }}</small></div><div class="grid gap-2 rounded-lg border border-[#dce8df] bg-white p-3"><span class="text-[9px] font-bold tracking-wider text-[#8ba095]">{{ t.previewSignal }}</span><strong class="text-xs text-[#244b3a]">{{ t.previewDatabase }}</strong><small class="text-[10px] text-[#7e9285]">{{ t.previewSamePeriod }}</small></div></div>
                  <div class="mt-3 flex gap-3 rounded-r-lg border-l-[3px] border-[#2b966c] bg-[#eaf4ed] p-3"><span class="text-xl leading-4 text-[#23865e]" aria-hidden="true">↳</span><div><strong class="text-[11px] text-[#23563e]">{{ t.previewAdvice }}</strong><p class="mt-1 text-[10px] leading-relaxed text-[#547361]">{{ t.previewAdviceBody }}</p></div></div>
                  <div class="mt-4 flex h-8 items-end gap-1.5 border-b border-[#d5e3d8]" aria-hidden="true"><span v-for="(height, index) in [18,27,42,68,93,93,64,27,68,42,18,18]" :key="index" class="flex-1 rounded-t-sm bg-[#83bfa0]" :style="{ height: `${height}%` }"></span></div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section class="border-b border-[#d6e5d8] bg-[#e8f1e9] dark:border-[#273b2e] dark:bg-[#111c15]" :aria-label="locale === 'tr' ? 'Ürün özeti' : 'Product summary'"><div class="mx-auto flex min-h-[102px] w-[calc(100%-36px)] max-w-[1336px] flex-wrap items-center justify-center gap-x-2 py-5 text-center text-sm leading-relaxed text-[#345b47] dark:text-[#cadbcf] sm:w-[calc(100%-72px)] sm:text-base">{{ t.intro }} <strong class="text-[#146442] dark:text-[#a5e7b4]">{{ t.introStrong }}</strong></div></section>

      <section id="nasil-calisir" class="bg-[#fafbf7] py-20 dark:bg-[#0b100d] lg:py-28" aria-labelledby="how-title"><div class="mx-auto w-[calc(100%-36px)] max-w-[1336px] sm:w-[calc(100%-72px)]"><div class="max-w-[680px]"><p class="mb-5 text-[11px] font-extrabold tracking-[.17em] text-[#288361] dark:text-[#8ce2a8]">{{ t.howKicker }}</p><h2 id="how-title" class="font-serif text-[clamp(38px,4vw,56px)] leading-[1.12] tracking-[-.055em]">{{ t.howTitle }}</h2><p class="mt-5 max-w-[540px] text-base leading-relaxed text-[#74887b] dark:text-[#a5b9a9]">{{ t.howBody }}</p></div><div class="mt-14 grid gap-5 md:grid-cols-3"><article v-for="(step, index) in t.steps" :key="index" class="relative rounded-xl border border-[#d9e7db] bg-white p-8 shadow-sm dark:border-[#304634] dark:bg-[#17231a]"><span class="absolute top-8 right-8 text-sm font-bold text-[#b4cbbc] dark:text-[#91ab99]">0{{ index + 1 }}</span><div class="grid size-16 place-items-center rounded-xl bg-[#e9f3eb] text-[36px] text-[#167650] dark:bg-[#254634] dark:text-[#a5e7b4]" aria-hidden="true">{{ ["⌁", "◎", "↗"][index] }}</div><h3 class="mt-9 text-[22px] font-bold tracking-tight text-[#0f5b43] dark:text-[#f1f7ef]">{{ step.title }}</h3><p class="mt-3 text-sm leading-[1.7] text-[#74887b] dark:text-[#a5b9a9]">{{ step.description }}</p></article></div></div></section>

      <section class="bg-[#153f32] py-20 text-[#f3f9f2] lg:py-26" aria-labelledby="feature-title"><div class="mx-auto grid w-[calc(100%-36px)] max-w-[1336px] items-center gap-14 sm:w-[calc(100%-72px)] lg:grid-cols-2 lg:gap-28"><div><p class="mb-5 text-[11px] font-extrabold tracking-[.17em] text-[#91d3ac]">{{ t.featureKicker }}</p><h2 id="feature-title" class="font-serif text-[clamp(38px,4vw,56px)] leading-[1.12] tracking-[-.055em] text-white">{{ t.featureTitle }}</h2><p class="mt-6 max-w-[610px] text-base leading-[1.75] text-[#c2d8c9]">{{ t.featureBody }}</p><a class="mt-8 inline-flex items-center gap-3 border-b border-[#7bb693] pb-1 text-sm font-bold text-[#e4f4e7] focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-amber-400" href="/login">{{ t.featureLink }} <span aria-hidden="true">↗</span></a></div><div class="border-t border-[#5a7968]"><div v-for="(item, index) in t.featureItems" :key="item.title" class="grid grid-cols-[65px_1fr] gap-x-2 border-b border-[#5a7968] py-6"><span class="row-span-2 text-xs text-[#8bcaa0]">0{{ index + 1 }} /</span><strong class="text-lg text-white">{{ item.title }}</strong><p class="mt-1 text-sm leading-relaxed text-[#b8d0bf]">{{ item.description }}</p></div></div></div></section>

      <section id="kimler-icin" class="bg-[#f4f8f3] py-20 dark:bg-[#101a13] lg:py-28" aria-labelledby="audience-title"><div class="mx-auto w-[calc(100%-36px)] max-w-[1336px] sm:w-[calc(100%-72px)]"><p class="mb-5 text-[11px] font-extrabold tracking-[.17em] text-[#288361] dark:text-[#8ce2a8]">{{ t.audienceKicker }}</p><h2 id="audience-title" class="max-w-[690px] font-serif text-[clamp(38px,4vw,56px)] leading-[1.12] tracking-[-.055em]">{{ t.audienceTitle }}</h2><div class="mt-14 grid gap-4 md:grid-cols-3"><article v-for="audience in t.audiences" :key="audience.title" class="min-h-[215px] border-t-2 border-[#1d6e4d] bg-white p-7 dark:border-[#8ce2a8] dark:bg-[#19271d]"><span class="text-2xl text-[#146442] dark:text-[#a5e7b4]" aria-hidden="true">{{ audience.symbol }}</span><h3 class="mt-8 text-xl font-bold text-[#0f5b43] dark:text-[#f1f7ef]">{{ audience.title }}</h3><p class="mt-2 text-sm leading-relaxed text-[#65796b]">{{ audience.description }}</p></article></div></div></section>

      <section class="bg-[#fafbf7] py-20 dark:bg-[#0b100d] lg:py-28" aria-labelledby="interest-title"><div class="mx-auto w-[calc(100%-36px)] max-w-[1336px] sm:w-[calc(100%-72px)]"><p class="mb-5 text-[11px] font-extrabold tracking-[.17em] text-[#288361] dark:text-[#8ce2a8]">{{ t.interestKicker }}</p><h2 id="interest-title" class="max-w-[700px] font-serif text-[clamp(38px,4vw,56px)] leading-[1.12] tracking-[-.055em]">{{ t.interestTitle }}</h2><div class="mt-12 grid gap-4 md:grid-cols-3"><article v-for="interest in t.interests" :key="interest.id" class="flex min-h-[270px] flex-col border border-[#d9e7db] bg-white p-7 dark:border-[#405946] dark:bg-[#17231a]"><h3 class="text-2xl font-bold tracking-tight">{{ interest.title }}</h3><p class="mt-4 flex-1 text-sm leading-[1.7] text-[#65796b]">{{ interest.description }}</p><a class="mt-8 inline-flex w-fit items-center gap-2 border-b border-[#68a48a] pb-1 text-sm font-bold text-[#155d45] dark:border-[#76a887] dark:text-[#cce9d3] hover:text-[#0c8153] focus-visible:outline-3 focus-visible:outline-amber-400" :href="`/contact?interest=${interest.id}`">{{ t.interestLink }} <span aria-hidden="true">↗</span></a></article></div></div></section>

      <section class="bg-[#164936] py-16" aria-labelledby="close-title"><div class="mx-auto flex w-[calc(100%-36px)] max-w-[1336px] flex-col items-start justify-between gap-8 sm:w-[calc(100%-72px)] lg:flex-row lg:items-center"><div><p class="mb-5 text-[11px] font-extrabold tracking-[.17em] text-[#91d3ac]">SENTINELAI</p><h2 id="close-title" class="max-w-[750px] font-serif text-[clamp(36px,4vw,52px)] leading-[1.12] tracking-[-.055em] text-white">{{ t.closeTitle }}</h2></div><a class="inline-flex min-h-[54px] shrink-0 items-center gap-7 rounded-lg bg-[#f4f8ec] px-6 text-sm font-bold text-[#174a37] hover:bg-white focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-amber-400" href="/contact">{{ t.free }} <span class="text-lg font-normal" aria-hidden="true">↗</span></a></div></section>
    </main>

    <footer class="border-t border-[#d5e2d7] bg-[#f9fbf7] dark:border-[#304634] dark:bg-[#0b100d]"><div class="mx-auto flex min-h-[108px] w-[calc(100%-36px)] max-w-[1336px] flex-col items-start justify-center gap-3 py-7 sm:w-[calc(100%-72px)] sm:flex-row sm:items-center sm:gap-8"><a class="text-2xl leading-none font-extrabold tracking-[-.075em] text-[#0f5b43] dark:text-[#f1f7ef]" href="/" :aria-label="locale === 'tr' ? 'SentinelAI ana sayfa' : 'SentinelAI home'">sentinel<span class="text-[#288361] dark:text-[#8ce2a8]">AI</span></a><p class="flex-1 text-sm text-[#74887b] dark:text-[#a5b9a9]">{{ t.footer }}</p><a class="text-sm font-bold text-[#275f47] hover:text-[#11845a]" href="/login">{{ t.login }}</a></div></footer>
  </div>
</template>
