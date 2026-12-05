<script setup lang="ts">
import { computed, reactive, ref } from "vue";
import ThemeToggle from "./ThemeToggle.vue";
import LanguageMenu from "./LanguageMenu.vue";

const props = defineProps<{ locale: "tr" | "en"; theme: "light" | "dark" }>();
const emit = defineEmits<{ "change-locale": [locale: "tr" | "en"]; "toggle-theme": [] }>();
const copy = {
  tr: {
    back: "Ana sayfaya dön", login: "Giriş yap", title: "Ekibinizin servislerini birlikte inceleyelim.", body: "SentinelAI servis ölçümlerini, ilişkili olayları ve inceleme kanıtlarını bir araya getirir. Nasıl kullanmak istediğinizi anlatın. Ekibimiz erişim ve kurulum için sizinle iletişime geçsin.", formTitle: "Ekibimizle konuşun", formBody: "Kısaca kendinizden ve ekibinizden bahsedin. Size nasıl yardımcı olabileceğimizi konuşalım.", first: "Ad", last: "Soyad", email: "İş e-postası", phone: "Telefon (isteğe bağlı)", country: "Ülke", company: "Kurum adı", size: "Ekip büyüklüğü", sizePlaceholder: "Seçin", sizeSmall: "1–10 kişi", sizeMedium: "11–50 kişi", sizeLarge: "51–200 kişi", sizeEnterprise: "200+ kişi", interest: "En çok hangi konuda destek arıyorsunuz?", interestPlaceholder: "Seçin", interestMonitoring: "Servis izleme", interestIncidents: "Olayları birleştirme", interestRootCause: "Kök neden incelemesi", interestOther: "Diğer", details: "Eklemek istedikleriniz (isteğe bağlı)", detailsPlaceholder: "İzlediğiniz servisler veya mevcut süreciniz hakkında kısaca yazabilirsiniz.", submit: "E-posta ile talep hazırla", noEmail: "Talep adresi henüz yapılandırılmadı. Lütfen daha sonra tekrar deneyin.", composed: "E-posta uygulamanız açıldı. Talebin iletilmesi için hazırlanan e-postayı gönderin.", sendError: "E-posta uygulaması açılamadı. Lütfen cihazınızın e-posta ayarlarını kontrol edin.",
  },
  en: {
    back: "Back to home", login: "Sign in", title: "Let's look at your services together.", body: "SentinelAI brings service metrics, related incidents, and investigation evidence together. Tell us what you need so our team can discuss access and setup with you.", formTitle: "Talk to our team", formBody: "Share a few details so we can find the right way to get you access.", first: "First name", last: "Last name", email: "Work email", phone: "Phone (optional)", country: "Country", company: "Company", size: "Team size", sizePlaceholder: "Select", sizeSmall: "1–10 people", sizeMedium: "11–50 people", sizeLarge: "51–200 people", sizeEnterprise: "200+ people", interest: "What would you like help with?", interestPlaceholder: "Select", interestMonitoring: "Service monitoring", interestIncidents: "Incident correlation", interestRootCause: "Root cause investigation", interestOther: "Other", details: "Anything else? (optional)", detailsPlaceholder: "Tell us briefly about your services or current process.", submit: "Prepare email request", noEmail: "The request address is not configured yet. Please try again later.", composed: "Your email app is open. Send the prepared message to submit your request.", sendError: "Your email app could not be opened. Please check your device's email settings.",
  },
} as const;
const t = computed(() => copy[props.locale]);
const requestedInterest = new URLSearchParams(window.location.search).get("interest");
const form = reactive({ first: "", last: "", email: "", phone: "", country: "", company: "", size: "", interest: ["monitoring", "incidents", "root_cause"].includes(requestedInterest ?? "") ? requestedInterest! : "", details: "" });
const feedback = ref<"" | "noEmail" | "composed" | "sendError">("");
const contactEmail = import.meta.env.VITE_CONTACT_EMAIL?.trim() ?? "";

function submit() {
  if (!contactEmail) { feedback.value = "noEmail"; return; }
  const subject = props.locale === "tr" ? "SentinelAI erişim talebi" : "SentinelAI access request";
  const body = [
    `${t.value.first}: ${form.first.trim()}`,
    `${t.value.last}: ${form.last.trim()}`,
    `${t.value.email}: ${form.email.trim()}`,
    `${t.value.phone}: ${form.phone.trim() || "—"}`,
    `${t.value.country}: ${form.country.trim()}`,
    `${t.value.company}: ${form.company.trim()}`,
    `${t.value.size}: ${form.size}`,
    `${t.value.interest}: ${form.interest}`,
    `${t.value.details}: ${form.details.trim() || "—"}`,
  ].join("\n");
  try {
    window.location.href = `mailto:${encodeURIComponent(contactEmail)}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
    feedback.value = "composed";
  } catch { feedback.value = "sendError"; }
}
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
      <section aria-labelledby="contact-title">
        <RouterLink to="/" class="text-sm font-semibold text-link hover:underline">← {{ t.back }}</RouterLink>

        <h1 id="contact-title" class="mt-12 max-w-[680px] font-serif text-[clamp(40px,5vw,72px)] leading-[1.08] font-medium tracking-[-.04em] text-heading">{{ t.title }}</h1>
        <p class="mt-8 max-w-[600px] text-base leading-[1.8] text-muted sm:text-lg">{{ t.body }}</p>
      </section>
      <section class="rounded-xl border border-line bg-surface-alt p-6 sm:p-9 lg:p-12" aria-labelledby="form-title">
        <h2 id="form-title" class="font-serif text-[clamp(30px,3vw,42px)] font-medium tracking-[-.03em] text-heading">{{ t.formTitle }}</h2>
        <p class="mt-3 max-w-[530px] text-sm leading-relaxed text-muted">{{ t.formBody }}</p>
        <form class="mt-9 grid gap-5 sm:grid-cols-2" @submit.prevent="submit">
          <label class="grid gap-2 text-sm font-semibold">{{ t.first }} *<input v-model.trim="form.first" required autocomplete="given-name" maxlength="100" class="min-h-12 w-full min-w-0 rounded-md border border-control-line bg-control px-3 text-ink placeholder:text-muted focus:border-primary focus:outline-none focus:ring-3 focus:ring-primary/30" /></label>
          <label class="grid gap-2 text-sm font-semibold">{{ t.last }} *<input v-model.trim="form.last" required autocomplete="family-name" maxlength="100" class="min-h-12 w-full min-w-0 rounded-md border border-control-line bg-control px-3 text-ink placeholder:text-muted focus:border-primary focus:outline-none focus:ring-3 focus:ring-primary/30" /></label>
          <label class="grid gap-2 text-sm font-semibold sm:col-span-2">{{ t.email }} *<input v-model.trim="form.email" required type="email" autocomplete="email" maxlength="254" placeholder="name@example.com" class="min-h-12 w-full min-w-0 rounded-md border border-control-line bg-control px-3 text-ink placeholder:text-muted focus:border-primary focus:outline-none focus:ring-3 focus:ring-primary/30" /></label>
          <label class="grid gap-2 text-sm font-semibold">{{ t.phone }}<input v-model.trim="form.phone" type="tel" autocomplete="tel" maxlength="40" class="min-h-12 w-full min-w-0 rounded-md border border-control-line bg-control px-3 text-ink placeholder:text-muted focus:border-primary focus:outline-none focus:ring-3 focus:ring-primary/30" /></label>
          <label class="grid gap-2 text-sm font-semibold">{{ t.country }} *<input v-model.trim="form.country" required autocomplete="country-name" maxlength="100" class="min-h-12 w-full min-w-0 rounded-md border border-control-line bg-control px-3 text-ink placeholder:text-muted focus:border-primary focus:outline-none focus:ring-3 focus:ring-primary/30" /></label>
          <label class="grid gap-2 text-sm font-semibold">{{ t.company }} *<input v-model.trim="form.company" required autocomplete="organization" maxlength="150" class="min-h-12 w-full min-w-0 rounded-md border border-control-line bg-control px-3 text-ink placeholder:text-muted focus:border-primary focus:outline-none focus:ring-3 focus:ring-primary/30" /></label>
          <label class="grid gap-2 text-sm font-semibold">{{ t.size }} *<select v-model="form.size" required class="min-h-12 w-full min-w-0 rounded-md border border-control-line bg-control px-3 text-ink placeholder:text-muted focus:border-primary focus:outline-none focus:ring-3 focus:ring-primary/30"><option disabled value="">{{ t.sizePlaceholder }}</option><option value="1–10">{{ t.sizeSmall }}</option><option value="11–50">{{ t.sizeMedium }}</option><option value="51–200">{{ t.sizeLarge }}</option><option value="200+">{{ t.sizeEnterprise }}</option></select></label>
          <label class="grid gap-2 text-sm font-semibold">{{ t.interest }} *<select v-model="form.interest" required class="min-h-12 w-full min-w-0 rounded-md border border-control-line bg-control px-3 text-ink placeholder:text-muted focus:border-primary focus:outline-none focus:ring-3 focus:ring-primary/30"><option disabled value="">{{ t.interestPlaceholder }}</option><option value="monitoring">{{ t.interestMonitoring }}</option><option value="incidents">{{ t.interestIncidents }}</option><option value="root_cause">{{ t.interestRootCause }}</option><option value="other">{{ t.interestOther }}</option></select></label>
          <label class="grid gap-2 text-sm font-semibold sm:col-span-2">{{ t.details }}<textarea v-model.trim="form.details" :placeholder="t.detailsPlaceholder" maxlength="1000" rows="4" class="rounded-md border border-control-line bg-control p-3 text-ink placeholder:text-muted focus:border-primary focus:outline-none focus:ring-3 focus:ring-primary/30"></textarea></label>
          <div class="sm:col-span-2"><button type="submit" class="min-h-12 rounded-lg bg-primary px-6 text-sm font-bold text-on-primary hover:bg-primary-hover focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-focus">{{ t.submit }}</button><p v-if="feedback" class="mt-4 text-sm" :class="feedback === 'composed' ? 'text-link' : 'text-danger'" role="status">{{ t[feedback] }}</p></div>
        </form>
      </section>
    </main>
  </div>
</template>
