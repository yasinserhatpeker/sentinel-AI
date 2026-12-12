<script setup lang="ts">
import BrandMark from "../shared/BrandMark.vue";
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from "vue";
import ThemeToggle from "./ThemeToggle.vue";
import LanguageMenu from "./LanguageMenu.vue";
import LandingCapability from "./landing/LandingCapability.vue";

const props = defineProps<{ locale: "tr" | "en"; theme: "light" | "dark" }>();
const emit = defineEmits<{ "change-locale": [locale: "tr" | "en"]; "toggle-theme": [] }>();
const year = new Date().getFullYear();
const translations = {
  tr: {
    skip: "İçeriğe geç", home: "SentinelAI ana sayfa", sections: "Sayfa bölümleri", menuOpen: "Menüyü aç", menuClose: "Menüyü kapat",
    productNav: "Ürün", securityNav: "Güvenlik", plansNav: "Planlar", faqNav: "SSS", login: "Giriş yap", signup: "Kayıt ol", demo: "Demo isteyin", start: "Ücretsiz başlayın",
    strip: "Demo ortamında bir servisi yavaşlatın ve SentinelAI'ın olayı nasıl bulduğunu izleyin.", stripLink: "Demo isteyin",
    heroBefore: "Bir servis yavaşladığında", heroEmphasis: "nerede başladığını", heroAfter: "görün.",
    heroBody: "SentinelAI servis ölçümlerinizi izler, birbiriyle ilgili sapmaları tek bir olayda toplar ve ekibinize önce nereye bakacağını gösterir.",
    heroShotAlt: "SentinelAI genel durum ekranında süren olay, servislerin yanıt süresi ve durumu",
    factsLabel: "Kısaca",
    flowLabel: "Bir olay nasıl ilerler",
    flow: [
      { title: "Sapma", body: "Bir servisin yanıt süresi ya da hata oranı kendi normalinin dışına çıkar." },
      { title: "Olay", body: "Aynı zamanda sapan ve birbirine bağlı servisler tek bir olayda toplanır." },
      { title: "İlk adım", body: "Olay sayfası önce hangi servise ve hangi ölçüme bakılacağını gösterir." },
    ],
    facts: ["Kod değişikliği olmadan OpenTelemetry ile bağlanır", "İstek gövdesi ve kişisel veri saklanmaz", "Ham ölçümler varsayılan olarak 3 gün sonra silinir", "Tek oturum açma, roller ve denetim kaydı"],
    productTitle: "Sapmadan olaya, olaydan ilk adıma.",
    productBody: "Panelden alınmış gerçek ekranlar. Görüntüler demo ortamındaki servis trafiğinden alınmıştır.",
    capabilities: [
      { title: "Her servis kendi normaliyle ölçülür.", body: "Sentinel her servisin yanıt süresini, hata oranını ve kaynak kullanımını her dakika o servisin alışılmış davranışıyla karşılaştırır. Fark büyüdüğünde o dakika sapma haritasında işaretlenir.", image: "detect", alt: "Son bir saatte Sentinel'in fark ettiği sapmaları gösteren sapma haritası", width: 1625, height: 876 },
      { title: "İlgili sapmalar tek olayda toplanır.", body: "Yakın zamanda ve birbirine bağlı servislerde görülen sapmalar ayrı ayrı uyarı olarak gelmez. Olay sayfası etkilenen servisi, başlangıç saatini ve ölçümün nasıl değiştiğini gösterir.", image: "group", alt: "Olay listesi ve seçili olayın özeti", width: 1518, height: 539 },
      { title: "Değişim sayılarla anlatılır.", body: "Sentinel neyin ne kadar değiştiğini yazar, sapmanın düzeyini gösterir ve önce bakılacak yerleri sıralar. Öneriler yol gösterir, sistemlerinizde kendiliğinden bir şey değiştirmez.", image: "guide", alt: "Yanıt süresindeki değişimi, sapma düzeyini ve önerilen adımı gösteren olay bulgusu", width: 1518, height: 417 },
      { title: "Olay açıldığında ve kapandığında haberiniz olur.", body: "Bildirimler uygulama içinde, Slack'te ya da Microsoft Teams'te görünür. Her kişi hangi olayları duymak istediğini kendisi seçer.", image: "notify", alt: "Açılan ve kapanan olayların bildirimleri", width: 1625, height: 1076 },
    ],
    connectTitle: "Üç adımda bağlanın.", connectBody: "Uygulama kodunuzu değiştirmeniz gerekmez. Kurulum sayfası her adımda yol gösterir.",
    connectSteps: [
      { title: "Anahtar oluşturun", description: "Kurulum sayfasında projeniz için bir bağlantı anahtarı oluşturun." },
      { title: "Hazır ayarı kopyalayın", description: "Servisleriniz ölçüm üretiyorsa size uyan yolu seçip ayarı kopyalamanız yeterli." },
      { title: "Bağlantıyı kontrol edin", description: "İlk ölçümler geldiğinde Kurulum sayfası bunu kendiliğinden gösterir." },
    ],
    securityTitle: "Erişimi siz yönetirsiniz, veriyi az tutarız.",
    securityBody: "Kurumsal bir ekibin ilk soracağı sorular ve cevapları.",
    accessTitle: "Erişim", dataTitle: "Veri",
    access: [
      { id: "sso", title: "Tek oturum açma", description: "Kurumsal planda ekibiniz kurum hesabıyla OpenID Connect üzerinden girer. İsterseniz projede yalnızca bu yol açık kalır." },
      { id: "roles", title: "Roller", description: "Sahip, yönetici, operatör ve izleyici rolleriyle kimin neyi değiştirebileceğini belirleyin." },
      { id: "audit", title: "Denetim kaydı", description: "Üye, rol, bağlantı ve ayar değişiklikleri kimin yaptığıyla birlikte kaydedilir ve dışa aktarılabilir." },
    ],
    data: [
      { id: "measurements", title: "Yalnızca ölçümler", description: "Yanıt süresi, hata oranı ve kaynak kullanımı gibi değerler alınır. İstek gövdeleri, başlıklar, kullanıcı bilgileri ve log metinleri saklanmadan atılır." },
      { id: "code", title: "Kodunuza erişmeyiz", description: "SentinelAI kaynak kodunuzu, dosyalarınızı ya da depolarınızı görmez. Bağlantı yalnızca ölçüm gönderimiyle kurulur." },
      { id: "retention", title: "Kısa saklama", description: "Ham ölçümler varsayılan olarak 3 gün sonra silinir. Grafikler dakikalık özetlerden çalışır." },
      { id: "advisory", title: "Son karar sizde", description: "Sentinel'in önerileri yol gösterir. Sistemlerinizde hiçbir değişikliği kendisi yapmaz." },
    ],
    integrationsTitle: "Kullandığınız araçlarla çalışır.",
    integrationUses: ["Ölçüm gönderimi", "Olay bildirimleri", "Olay bildirimleri", "Tek oturum açma"],
    plansTitle: "İhtiyacınıza göre başlayın.", plansBody: "Kişisel kullanım için ücretsiz hesap açın. Ekibiniz büyüdükçe planınızı genişletin.",
    plans: [
      { id: "free", name: "Ücretsiz", tagline: "Kişisel kullanım ve küçük projeler için", features: ["1 proje", "Sınırsız servis", "Olaylar ve zaman çizelgesi", "Sentinel'in inceleme önerileri", "Kod değiştirmeden kurulum"], cta: "Kayıt ol", to: "/kayit", highlight: false },
      { id: "premium", name: "Premium", tagline: "Büyüyen ekipler için", features: ["5 proje", "Sınırsız servis", "Üretim ve test ortamları ayrı ayrı", "Ücretsiz plandaki her şey"], cta: "Premium'a geçin", to: "/contact?interest=monitoring", highlight: true },
      { id: "enterprise", name: "Kurumsal", tagline: "Kurumlar ve geniş ekipler için", features: ["Proje sayısına göre fiyatlandırma", "Sınırsız servis", "Tek oturum açma (OpenID Connect)", "Kurulum ve entegrasyon desteği"], cta: "Bizimle görüşün", to: "/contact", highlight: false },
    ],
    faqTitle: "Sıkça sorulan sorular",
    faqs: [
      { q: "SentinelAI hangi verileri topluyor?", a: "Yalnızca servis ölçümlerini toplar. Yanıt süresi, hata oranı, işlemci, bellek, veritabanı ve kuyruk değerleri ile istek kayıtlarının izin verilen alanları alınır. İstek gövdeleri, kişisel veriler ve serbest metin loglar saklanmaz." },
      { q: "Servislerimi nasıl bağlarım?", a: "Kurulum sayfası sizi üç adımda yönlendirir. Bir anahtar oluşturun, size uyan yolu seçip hazır ayarı kopyalayın ve bağlantıyı kontrol edin. Servisleriniz OpenTelemetry ile ölçüm üretiyorsa uygulama kodunuzu değiştirmeniz gerekmez. İlk ölçümler birkaç dakika içinde panelde görünür." },
      { q: "Ekibimiz kurum hesabıyla girebilir mi?", a: "Evet. Kurumsal planda proje sahibi bir OpenID Connect sağlayıcısı tanımlar ve ekip kurum hesabıyla girer. Hesaplar e-posta adresine göre kendiliğinden birleştirilmez. Her kişi kendi hesabını bir kez bağlar." },
      { q: "Kimin neyi değiştirdiğini görebilir miyiz?", a: "Evet. Üye, rol, bildirim ve tek oturum açma ayarlarındaki değişiklikler denetim kaydına yazılır. Kayıtlar belirli bir tarih aralığı için dışa aktarılabilir." },
      { q: "Ücretsiz planda neler var?", a: "Bir proje ve bu projedeki bütün servislerin izlenmesi, olayların tek akışta birleştirilmesi ve Sentinel'in inceleme önerileri ücretsiz plana dahildir. Daha fazla proje için Premium'a yükseltebilirsiniz. Süre sınırı yoktur ve kart bilgisi istenmez." },
      { q: "Sentinel'in önerileri kendiliğinden işlem yapar mı?", a: "Hayır. Sentinel nereden başlayacağınızı gösterir, sistemlerinizde hiçbir değişikliği kendisi yapmaz. Son kararı her zaman ekibiniz verir." },
      { q: "Verilerim ne kadar süre saklanır?", a: "Ham ölçümler varsayılan olarak üç gün sonra silinir. Grafikler ve olay geçmişi dakikalık özetlerden çalışır." },
    ],
    faqMore: "Aklınıza takılan başka bir şey varsa", faqContact: "bize yazın",
    closingTitle: "Kendi servislerinizle deneyin.", closingBody: "Ücretsiz hesapla bir projeyi bağlayın ya da ekibimizle birlikte kurulumu planlayın.",
    footerTagline: "Servis izleme ve olay inceleme.", footerProduct: "Ürün", footerAccount: "Hesap", footerCompany: "Şirket", footerContact: "İletişim",
    copyright: "Tüm hakları saklıdır.",
  },
  en: {
    skip: "Skip to content", home: "SentinelAI home", sections: "Page sections", menuOpen: "Open menu", menuClose: "Close menu",
    productNav: "Product", securityNav: "Security", plansNav: "Plans", faqNav: "FAQ", login: "Sign in", signup: "Sign up", demo: "Request a demo", start: "Start free",
    strip: "Slow down a service in the demo environment and watch SentinelAI find the incident.", stripLink: "Request a demo",
    heroBefore: "When a service slows down, see", heroEmphasis: "where it started", heroAfter: "",
    heroBody: "SentinelAI watches your service measurements, groups related deviations into one incident and shows your team where to look first.",
    heroShotAlt: "SentinelAI overview with the running incident, service response times and status",
    factsLabel: "In short",
    flowLabel: "How an incident unfolds",
    flow: [
      { title: "Deviation", body: "A service's latency or error rate moves outside its own normal." },
      { title: "Incident", body: "Services that deviate at the same time and depend on each other become one incident." },
      { title: "First step", body: "The incident page shows which service and which measurement to check first." },
    ],
    facts: ["Connects through OpenTelemetry with no code changes", "No request bodies or personal data stored", "Raw measurements deleted after 3 days by default", "Single sign-on, roles and audit trail"],
    productTitle: "From a deviation to an incident to the first step.",
    productBody: "Real screens from the dashboard, recorded from service traffic in the demo environment.",
    capabilities: [
      { title: "Each service is measured against its own normal.", body: "Every minute, Sentinel compares each service's latency, error rate and resource use with that service's usual behavior. When the gap grows, that minute is marked on the deviation map.", image: "detect", alt: "Deviation map with the deviations Sentinel noticed in the last hour", width: 1625, height: 876 },
      { title: "Related deviations become one incident.", body: "Deviations that happen close together, or in services that depend on each other, do not arrive as separate alerts. The incident page shows the affected service, when it started and how the measurement changed.", image: "group", alt: "Incident list and the summary of the selected incident", width: 1518, height: 539 },
      { title: "The change is told in numbers.", body: "Sentinel writes what changed and by how much, shows how strong the deviation is and lists where to look first. Suggestions guide you and never change your systems on their own.", image: "guide", alt: "Incident finding with the latency change, deviation level and a suggested step", width: 1518, height: 417 },
      { title: "Hear when an incident opens and when it closes.", body: "Notifications appear in the app, in Slack or in Microsoft Teams. Each person chooses which incidents they want to hear about.", image: "notify", alt: "Notifications for opened and closed incidents", width: 1625, height: 1076 },
    ],
    connectTitle: "Connect in three steps.", connectBody: "No application code changes. The setup page guides you through each step.",
    connectSteps: [
      { title: "Create a key", description: "Create a connection key for your project on the setup page." },
      { title: "Copy the settings", description: "If your services already report measurements, choose your path and copy the ready-made settings." },
      { title: "Check the connection", description: "The setup page shows the first measurements as soon as they arrive." },
    ],
    securityTitle: "You control access. We keep data to a minimum.",
    securityBody: "The first questions an enterprise team asks, answered.",
    accessTitle: "Access", dataTitle: "Data",
    access: [
      { id: "sso", title: "Single sign-on", description: "On the Enterprise plan your team signs in with company accounts through OpenID Connect. You can make it the only way into a project." },
      { id: "roles", title: "Roles", description: "Owner, admin, operator and viewer roles decide who can change what." },
      { id: "audit", title: "Audit trail", description: "Changes to members, roles, connections and settings are recorded with who made them, and can be exported." },
    ],
    data: [
      { id: "measurements", title: "Measurements only", description: "Values such as latency, error rate and resource use are kept. Request bodies, headers, user details and log text are dropped before storage." },
      { id: "code", title: "No access to your code", description: "SentinelAI never sees your source code, files or repositories. The connection is made by sending measurements only." },
      { id: "retention", title: "Short retention", description: "Raw measurements are deleted after 3 days by default. Charts run on per-minute summaries." },
      { id: "advisory", title: "Your team decides", description: "Sentinel's suggestions guide you. It never changes your systems on its own." },
    ],
    integrationsTitle: "Works with the tools you already use.",
    integrationUses: ["Sending measurements", "Incident notifications", "Incident notifications", "Single sign-on"],
    plansTitle: "Start with what you need.", plansBody: "Open a free account for personal use. Move up as your team grows.",
    plans: [
      { id: "free", name: "Free", tagline: "For personal use and small projects", features: ["1 project", "Unlimited services", "Incidents and timelines", "Sentinel's investigation suggestions", "Setup without code changes"], cta: "Sign up", to: "/kayit", highlight: false },
      { id: "premium", name: "Premium", tagline: "For growing teams", features: ["5 projects", "Unlimited services", "Separate production and test environments", "Everything in Free"], cta: "Move to Premium", to: "/contact?interest=monitoring", highlight: true },
      { id: "enterprise", name: "Enterprise", tagline: "For organizations and larger teams", features: ["Priced by project count", "Unlimited services", "Single sign-on (OpenID Connect)", "Setup and integration support"], cta: "Contact us", to: "/contact", highlight: false },
    ],
    faqTitle: "Frequently asked questions",
    faqs: [
      { q: "What data does SentinelAI collect?", a: "Only service measurements. Latency, error rate, CPU, memory, database and queue values, and a limited set of trace fields. Request bodies, personal data and free-text logs are never stored." },
      { q: "How do I connect my services?", a: "The setup page guides you in three steps. Create a key, choose how to connect and copy the ready-made settings, then check the connection. If your services already report through OpenTelemetry, no application code changes are needed. The first measurements appear on the dashboard within minutes." },
      { q: "Can our team sign in with company accounts?", a: "Yes. On the Enterprise plan the project owner adds an OpenID Connect provider and the team signs in with company accounts. Accounts are never joined by email address. Each person links their own account once." },
      { q: "Can we see who changed what?", a: "Yes. Changes to members, roles, notifications and single sign-on settings are written to the audit trail. Entries can be exported for a date range." },
      { q: "What is included in the free plan?", a: "One project with all of its services, related problems grouped into incidents, and Sentinel's investigation suggestions. Move to Premium for more projects. There is no time limit and no card is required." },
      { q: "Does Sentinel act on its own suggestions?", a: "No. Sentinel shows you where to start and never changes your systems on its own. Your team always makes the call." },
      { q: "How long is my data kept?", a: "Raw measurements are deleted after three days by default. Charts and incident history use per-minute summaries." },
    ],
    faqMore: "If there's anything else on your mind,", faqContact: "write to us",
    closingTitle: "Try it with your own services.", closingBody: "Connect a project on a free account, or plan the rollout with our team.",
    footerTagline: "Service monitoring and incident review.", footerProduct: "Product", footerAccount: "Account", footerCompany: "Company", footerContact: "Contact",
    copyright: "All rights reserved.",
  },
} as const;
const t = computed(() => translations[props.locale]);

// Real dashboard screenshots from the demo project (public/landing), one per language and theme,
// so the screens speak the language of the page around them.
// Bound as strings so Vite serves them from public/ at runtime instead of bundling them.
const shot = (name: string) => `/landing/${name}-${props.locale}-${props.theme === "dark" ? "dark" : "light"}.webp`;
const overviewSrc = computed(() => shot("overview"));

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
const sectionTitle = "text-[clamp(30px,3.4vw,48px)] leading-[1.08] font-normal tracking-[-.04em] text-heading";
const primaryButton = "inline-flex min-h-[46px] items-center justify-center rounded-md bg-primary px-6 text-[15px] font-semibold text-on-primary transition-colors hover:bg-primary-hover";
const secondaryButton = "inline-flex min-h-[46px] items-center justify-center rounded-md border border-control-line bg-card px-6 text-[15px] font-semibold text-heading transition-colors hover:bg-control-hover";
// Plain product names; the same in both languages.
const integrations = ["OpenTelemetry", "Slack", "Microsoft Teams", "OpenID Connect"];
</script>

<template>
  <div :class="{ dark: theme === 'dark' }" class="min-h-screen bg-surface font-sans text-ink">
    <a class="sr-only focus:not-sr-only focus:absolute focus:top-0 focus:left-5 focus:z-50 focus:rounded-b-lg focus:bg-card focus:px-5 focus:py-3" href="#main-content">{{ t.skip }}</a>

    <div class="landing-hero">
      <p class="border-b border-line bg-surface-alt">
        <span :class="container" class="flex min-h-10 flex-wrap items-center justify-center gap-x-3 gap-y-1 py-2 text-center text-sm text-ink">
          <span>{{ t.strip }}</span>
          <RouterLink :class="focusRing" class="font-semibold text-heading underline underline-offset-4 hover:text-link" to="/contact">{{ t.stripLink }}</RouterLink>
        </span>
      </p>
      <header ref="menuRoot" class="relative z-40 bg-transparent">
      <div :class="container" class="flex min-h-[76px] items-center gap-3 md:min-h-[84px] md:gap-5">
        <RouterLink :class="focusRing" class="mr-auto inline-flex items-center gap-2.5 text-[22px] leading-none text-heading md:text-[24px]" to="/" :aria-label="t.home"><BrandMark :size="30" /><span class="wordmark">SentinelAI</span></RouterLink>

        <nav class="hidden items-center gap-8 text-sm font-medium text-muted md:flex" :aria-label="t.sections">
          <a :class="focusRing" class="hover:text-heading" href="#urun">{{ t.productNav }}</a>
          <a :class="focusRing" class="hover:text-heading" href="#guvenlik">{{ t.securityNav }}</a>
          <a :class="focusRing" class="hover:text-heading" href="#planlar">{{ t.plansNav }}</a>
          <a :class="focusRing" class="hover:text-link" href="#sss">{{ t.faqNav }}</a>
        </nav>
        <div class="hidden items-center gap-3 md:flex">
          <ThemeToggle :theme="theme" :locale="locale" @toggle="emit('toggle-theme')" />
          <LanguageMenu :locale="locale" @change="emit('change-locale', $event)" />
          <RouterLink :class="focusRing" class="inline-flex min-h-[40px] items-center px-2 text-sm font-semibold text-muted hover:text-heading" to="/login">{{ t.login }}</RouterLink>
          <RouterLink :class="focusRing" class="inline-flex min-h-[40px] items-center rounded-md bg-primary px-4 text-sm font-semibold text-on-primary transition-colors hover:bg-primary-hover" to="/contact">{{ t.demo }}</RouterLink>
        </div>

        <button ref="menuButton" type="button" :class="focusRing" class="grid size-11 place-items-center rounded-lg border border-control-line bg-control text-heading hover:bg-control-hover md:hidden" :aria-expanded="menuOpen" aria-controls="landing-mobile-menu" :aria-label="menuOpen ? t.menuClose : t.menuOpen" @click="toggleMenu">
          <svg v-if="!menuOpen" class="size-5" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16" /></svg>
          <svg v-else class="size-5" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m6 6 12 12M18 6 6 18" /></svg>
        </button>
      </div>

      <div v-if="menuOpen" id="landing-mobile-menu" ref="menuPanel" class="absolute inset-x-0 top-full border-y border-line bg-card shadow-[0_18px_36px_rgba(13,30,50,.16)] md:hidden">
        <div :class="container" class="grid gap-1 py-4">
          <nav class="grid" :aria-label="t.sections">
            <a :class="focusRing" class="rounded-md px-2 py-3 text-base font-semibold text-heading hover:bg-control-hover" href="#urun" @click="closeMenu()">{{ t.productNav }}</a>
            <a :class="focusRing" class="rounded-md px-2 py-3 text-base font-semibold text-heading hover:bg-control-hover" href="#guvenlik" @click="closeMenu()">{{ t.securityNav }}</a>
            <a :class="focusRing" class="rounded-md px-2 py-3 text-base font-semibold text-heading hover:bg-control-hover" href="#planlar" @click="closeMenu()">{{ t.plansNav }}</a>
            <a :class="focusRing" class="rounded-md px-2 py-3 text-base font-semibold text-heading hover:bg-control-hover" href="#sss" @click="closeMenu()">{{ t.faqNav }}</a>
          </nav>
          <div class="mt-2 flex items-center gap-3 border-t border-line pt-4">
            <ThemeToggle :theme="theme" :locale="locale" @toggle="emit('toggle-theme')" />
            <LanguageMenu :locale="locale" @change="emit('change-locale', $event)" />
          </div>
          <div class="mt-3 grid gap-2">
            <RouterLink :class="focusRing" class="inline-flex min-h-12 items-center justify-center rounded-md bg-primary text-sm font-semibold text-on-primary" to="/contact">{{ t.demo }}</RouterLink>
            <RouterLink :class="focusRing" class="inline-flex min-h-12 items-center justify-center rounded-md border border-control-line text-sm font-semibold text-heading" to="/kayit">{{ t.start }}</RouterLink>
            <RouterLink :class="focusRing" class="inline-flex min-h-12 items-center justify-center rounded-md text-sm font-semibold text-muted" to="/login">{{ t.login }}</RouterLink>
          </div>
        </div>
      </div>
    </header>

      <main id="main-content">
        <section aria-labelledby="landing-title">
          <div :class="container" class="flex flex-col items-center pt-14 pb-14 text-center sm:pt-20 lg:pt-24">
            <h1 id="landing-title" class="max-w-[920px] text-[clamp(38px,5.6vw,74px)] leading-[1.04] font-normal tracking-[-.045em] text-balance text-heading">{{ t.heroBefore }} <span class="text-brand">{{ t.heroEmphasis }}</span>{{ t.heroAfter ? ` ${t.heroAfter}` : "." }}</h1>
            <p class="mt-7 max-w-[640px] text-[17px] leading-[1.65] text-pretty text-muted sm:text-lg">{{ t.heroBody }}</p>
            <div class="mt-10 flex flex-wrap items-center justify-center gap-3">
              <RouterLink :class="[focusRing, primaryButton]" to="/contact">{{ t.demo }}</RouterLink>
              <RouterLink :class="[focusRing, secondaryButton]" to="/kayit">{{ t.start }}</RouterLink>
            </div>
            <figure class="mt-16 w-full max-w-[1120px] lg:mt-20">
              <div class="overflow-hidden rounded-2xl border border-line bg-card p-1.5 shadow-[0_40px_80px_-30px_rgba(10,20,35,.4)]">
                <img :src="overviewSrc" :alt="t.heroShotAlt" width="2160" height="1350" class="block h-auto w-full rounded-xl" fetchpriority="high" decoding="async" />
              </div>
            </figure>
            <ol class="mt-12 grid w-full max-w-[1120px] gap-6 text-left sm:grid-cols-3 lg:mt-14" :aria-label="t.flowLabel">
              <li v-for="step in t.flow" :key="step.title" class="border-t border-line-strong pt-4">
                <p class="text-lg font-semibold tracking-tight text-heading">{{ step.title }}</p>
                <p class="mt-2 text-[15px] leading-relaxed text-muted">{{ step.body }}</p>
              </li>
            </ol>
          </div>
        </section>
      </main>
    </div>

    <div>
      <section class="border-y border-line bg-surface" :aria-label="t.factsLabel">
        <ul :class="container" class="grid gap-x-8 gap-y-4 py-8 sm:grid-cols-2 lg:grid-cols-4">
          <li v-for="(fact, index) in t.facts" :key="fact" class="flex items-start gap-3 text-[15px] leading-snug text-heading"><span class="mt-[6px] size-2 shrink-0 rounded-full" :class="`landing-mark-${index + 1}`" aria-hidden="true"></span>{{ fact }}</li>
        </ul>
      </section>

      <section id="urun" class="scroll-mt-4 py-20 lg:py-28" aria-labelledby="product-title">
        <div :class="container">
          <div class="mx-auto max-w-[760px] text-center">
            <h2 id="product-title" :class="sectionTitle">{{ t.productTitle }}</h2>
            <p class="mt-5 text-base leading-relaxed text-muted">{{ t.productBody }}</p>
          </div>
          <div class="mt-14 grid gap-6">
            <LandingCapability v-for="(item, index) in t.capabilities" :key="item.image" :index="index + 1" :title="item.title" :body="item.body" :image="shot(item.image)" :alt="item.alt" :width="item.width" :height="item.height" :reverse="index % 2 === 1" />
          </div>
        </div>
      </section>

      <section id="baglanti" class="scroll-mt-4 pb-20 lg:pb-28" aria-labelledby="connect-title">
        <div :class="container" class="landing-tint-2 grid gap-12 rounded-3xl px-8 py-14 sm:px-12 lg:grid-cols-[.9fr_1.1fr] lg:gap-20 lg:px-16 lg:py-20">
          <div>
            <h2 id="connect-title" :class="sectionTitle">{{ t.connectTitle }}</h2>
            <p class="mt-5 max-w-[460px] text-base leading-relaxed text-muted">{{ t.connectBody }}</p>
          </div>
          <ol class="grid gap-3">
            <li v-for="step in t.connectSteps" :key="step.title" class="rounded-2xl bg-card px-6 py-5">
              <h3 class="text-lg font-semibold tracking-tight text-heading">{{ step.title }}</h3>
              <p class="mt-1 text-[15px] leading-relaxed text-muted">{{ step.description }}</p>
            </li>
          </ol>
        </div>
      </section>

      <section id="guvenlik" class="scroll-mt-4 pb-14 lg:pb-16" aria-labelledby="security-title">
        <div :class="container">
          <div class="max-w-[720px]">
            <h2 id="security-title" :class="sectionTitle">{{ t.securityTitle }}</h2>
            <p class="mt-5 text-base leading-relaxed text-muted">{{ t.securityBody }}</p>
          </div>
          <div class="mt-14 grid gap-6 lg:grid-cols-[1fr_1.35fr]">
            <div class="landing-tint-4 rounded-3xl p-8 sm:p-10">
              <h3 class="text-sm font-semibold text-heading">{{ t.accessTitle }}</h3>
              <ul class="mt-4 grid">
                <li v-for="item in t.access" :key="item.id" :data-claim="item.id" class="border-t border-heading/10 py-5 first:border-t-0 first:pt-2">
                  <h4 class="text-lg font-semibold tracking-tight text-heading">{{ item.title }}</h4>
                  <p class="mt-1 text-[15px] leading-relaxed text-muted">{{ item.description }}</p>
                </li>
              </ul>
            </div>
            <div class="landing-tint-1 rounded-3xl p-8 sm:p-10">
              <h3 class="text-sm font-semibold text-heading">{{ t.dataTitle }}</h3>
              <ul class="mt-4 grid gap-x-10 sm:grid-cols-2">
                <li v-for="item in t.data" :key="item.id" :data-claim="item.id" class="border-t border-heading/10 py-5 sm:[&:nth-child(-n+2)]:border-t-0 sm:[&:nth-child(-n+2)]:pt-2 max-sm:first:border-t-0 max-sm:first:pt-2">
                  <h4 class="text-lg font-semibold tracking-tight text-heading">{{ item.title }}</h4>
                  <p class="mt-1 text-[15px] leading-relaxed text-muted">{{ item.description }}</p>
                </li>
              </ul>
            </div>
          </div>
        </div>
      </section>

      <section class="pb-20 lg:pb-28" aria-labelledby="integrations-title">
        <div :class="container" class="grid items-center gap-8 lg:grid-cols-[.8fr_1.2fr]">
          <div>
            <h2 id="integrations-title" class="text-[clamp(24px,2.4vw,32px)] leading-[1.12] font-normal tracking-[-.03em] text-heading">{{ t.integrationsTitle }}</h2>
          </div>
          <ul class="grid gap-3 sm:grid-cols-2">
            <li v-for="(name, index) in integrations" :key="name" class="rounded-2xl px-6 py-5" :class="`landing-tint-${index + 1}`">
              <span class="block text-base font-semibold text-heading">{{ name }}</span>
              <span class="mt-0.5 block text-sm text-muted">{{ t.integrationUses[index] }}</span>
            </li>
          </ul>
        </div>
      </section>

      <section id="planlar" class="scroll-mt-4 py-20 lg:py-28" aria-labelledby="plans-title">
        <div :class="container">
          <div class="max-w-[680px]">
            <h2 id="plans-title" :class="sectionTitle">{{ t.plansTitle }}</h2>
            <p class="mt-5 max-w-[540px] text-base leading-relaxed text-muted">{{ t.plansBody }}</p>
          </div>
          <div class="mt-14 grid gap-5 lg:grid-cols-3">
            <article v-for="(plan, planIndex) in t.plans" :key="plan.id" class="landing-plan relative flex flex-col rounded-2xl border bg-card p-8" :class="plan.highlight ? 'border-primary' : 'border-line'" :aria-labelledby="`plan-${plan.id}`">
              <h3 :id="`plan-${plan.id}`" class="text-[19px] font-semibold tracking-tight text-heading">{{ plan.name }}</h3>
              <p class="mt-1 text-sm text-muted">{{ plan.tagline }}</p>
              <ul class="mt-7 mb-8 grid gap-3 border-t border-line pt-6">
                <li v-for="feature in plan.features" :key="feature" class="flex items-start gap-3 text-sm leading-relaxed text-ink"><span class="landing-tint-mark mt-0.5 grid size-5 shrink-0 place-items-center rounded-full text-[11px]" :class="`landing-tint-${planIndex + 1}`" aria-hidden="true">✓</span>{{ feature }}</li>
              </ul>
              <RouterLink :class="[focusRing, plan.highlight ? primaryButton : secondaryButton]" class="mt-auto" :to="plan.to">{{ plan.cta }}</RouterLink>
            </article>
          </div>
        </div>
      </section>

      <section id="sss" class="scroll-mt-4 bg-surface-alt py-20 lg:py-28" aria-labelledby="faq-title">
        <div :class="container" class="grid gap-12 lg:grid-cols-[.8fr_1.2fr] lg:gap-20">
          <div>
            <h2 id="faq-title" :class="sectionTitle">{{ t.faqTitle }}</h2>
            <p class="mt-6 text-base text-muted">{{ t.faqMore }} <RouterLink :class="focusRing" class="font-semibold text-link underline underline-offset-4 hover:text-heading" to="/contact">{{ t.faqContact }}</RouterLink></p>
          </div>
          <div class="border-t border-line">
            <details v-for="(item, index) in t.faqs" :key="index" class="landing-faq group border-b border-line">
              <summary :class="focusRing" class="flex cursor-pointer list-none items-center justify-between gap-6 py-6 text-lg font-semibold text-heading">
                <span>{{ item.q }}</span>
                <span class="landing-faq-icon grid size-8 shrink-0 place-items-center rounded-full border border-line text-muted" aria-hidden="true">+</span>
              </summary>
              <p class="max-w-[680px] pb-6 text-base leading-[1.75] text-muted">{{ item.a }}</p>
            </details>
          </div>
        </div>
      </section>

      <section class="py-20 lg:py-28" aria-labelledby="closing-title">
        <div :class="container">
          <div class="landing-tint-3 rounded-3xl px-8 py-14 text-center sm:px-14 lg:py-20">
            <h2 id="closing-title" class="mx-auto max-w-[760px] text-[clamp(30px,3.4vw,48px)] leading-[1.08] font-normal tracking-[-.04em] text-heading">{{ t.closingTitle }}</h2>
            <p class="mx-auto mt-5 max-w-[560px] text-base leading-relaxed text-muted">{{ t.closingBody }}</p>
            <div class="mt-9 flex flex-wrap items-center justify-center gap-3">
              <RouterLink :class="[focusRing, primaryButton]" to="/contact">{{ t.demo }}</RouterLink>
              <RouterLink :class="[focusRing, secondaryButton]" to="/kayit">{{ t.start }}</RouterLink>
            </div>
          </div>
        </div>
      </section>
    </div>

    <footer class="border-t border-line bg-surface">
      <div :class="container" class="grid gap-10 py-14 md:grid-cols-[1.4fr_1fr_1fr_1fr]">
        <div>
          <RouterLink :class="focusRing" class="inline-flex items-center gap-2.5 text-[20px] leading-none text-heading" to="/" :aria-label="t.home"><BrandMark :size="26" /><span class="wordmark">SentinelAI</span></RouterLink>
          <p class="mt-4 max-w-[280px] text-sm text-muted">{{ t.footerTagline }}</p>
        </div>
        <nav :aria-label="t.footerProduct">
          <h2 class="text-sm font-semibold text-heading">{{ t.footerProduct }}</h2>
          <ul class="mt-4 grid gap-3 text-sm text-muted">
            <li><a :class="focusRing" class="hover:text-heading" href="#urun">{{ t.productNav }}</a></li>
            <li><a :class="focusRing" class="hover:text-heading" href="#guvenlik">{{ t.securityNav }}</a></li>
            <li><a :class="focusRing" class="hover:text-heading" href="#planlar">{{ t.plansNav }}</a></li>
            <li><a :class="focusRing" class="hover:text-heading" href="#sss">{{ t.faqNav }}</a></li>
          </ul>
        </nav>
        <nav :aria-label="t.footerAccount">
          <h2 class="text-sm font-semibold text-heading">{{ t.footerAccount }}</h2>
          <ul class="mt-4 grid gap-3 text-sm text-muted">
            <li><RouterLink :class="focusRing" class="hover:text-heading" to="/login">{{ t.login }}</RouterLink></li>
            <li><RouterLink :class="focusRing" class="hover:text-heading" to="/kayit">{{ t.signup }}</RouterLink></li>
          </ul>
        </nav>
        <nav :aria-label="t.footerCompany">
          <h2 class="text-sm font-semibold text-heading">{{ t.footerCompany }}</h2>
          <ul class="mt-4 grid gap-3 text-sm text-muted">
            <li><RouterLink :class="focusRing" class="hover:text-heading" to="/contact">{{ t.footerContact }}</RouterLink></li>
            <li><RouterLink :class="focusRing" class="hover:text-heading" to="/contact">{{ t.demo }}</RouterLink></li>
          </ul>
        </nav>
      </div>
      <div :class="container" class="border-t border-line py-6 text-sm text-muted">
        <p>© {{ year }} SentinelAI. {{ t.copyright }}</p>
      </div>
    </footer>
  </div>
</template>
