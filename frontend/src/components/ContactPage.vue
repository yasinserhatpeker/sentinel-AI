<script setup lang="ts">
import { computed, reactive, ref } from "vue";
import ThemeToggle from "./ThemeToggle.vue";

const props = defineProps<{ locale: "tr" | "en"; theme: "light" | "dark" }>();
const emit = defineEmits<{ "change-locale": [locale: "tr" | "en"]; "toggle-theme": [] }>();
const copy = {
  tr: {
    back: "Ana sayfaya dön", login: "Giriş yap", kicker: "ERİŞİM TALEBİ", title: "Ekibinizin servislerini birlikte inceleyelim.", body: "SentinelAI servis ölçümlerini, ilişkili olayları ve inceleme kanıtlarını bir araya getirir. Kullanım amacınızı paylaşın; ekibimiz erişim ve kurulum için sizinle iletişime geçsin.", note: "Talep göndermek ücretsizdir. Hesap erişimi ekibimizle görüşmenizin ardından sağlanır.", formTitle: "Ekibimizle konuşun", formBody: "Birkaç bilgi bırakın; size uygun erişim yolunu birlikte belirleyelim.", first: "Ad", last: "Soyad", email: "İş e-postası", phone: "Telefon (isteğe bağlı)", country: "Ülke", company: "Kurum adı", size: "Ekip büyüklüğü", sizePlaceholder: "Seçin", sizeSmall: "1–10 kişi", sizeMedium: "11–50 kişi", sizeLarge: "51–200 kişi", sizeEnterprise: "200+ kişi", interest: "En çok hangi konuda destek arıyorsunuz?", interestPlaceholder: "Seçin", interestMonitoring: "Servis izleme", interestIncidents: "Olayları birleştirme", interestRootCause: "Kök neden incelemesi", interestOther: "Diğer", details: "Eklemek istedikleriniz (isteğe bağlı)", detailsPlaceholder: "İzlediğiniz servisler veya mevcut süreciniz hakkında kısaca yazabilirsiniz.", submit: "E-posta ile talep hazırla", privacy: "Form, e-posta uygulamanızda bir taslak açar. Talebin iletilmesi için e-postayı göndermeniz gerekir.", noEmail: "Talep adresi henüz yapılandırılmadı. Lütfen daha sonra tekrar deneyin.", composed: "E-posta uygulamanız açıldı. Talebin iletilmesi için hazırlanan e-postayı gönderin.", sendError: "E-posta uygulaması açılamadı. Lütfen cihazınızın e-posta ayarlarını kontrol edin.", language: "Dil",
  },
  en: {
    back: "Back to home", login: "Sign in", kicker: "ACCESS REQUEST", title: "Let's look at your services together.", body: "SentinelAI brings service metrics, related incidents, and investigation evidence together. Tell us what you need so our team can discuss access and setup with you.", note: "Requesting access is free. Account access follows a conversation with our team.", formTitle: "Talk to our team", formBody: "Share a few details so we can find the right way to get you access.", first: "First name", last: "Last name", email: "Work email", phone: "Phone (optional)", country: "Country", company: "Company", size: "Team size", sizePlaceholder: "Select", sizeSmall: "1–10 people", sizeMedium: "11–50 people", sizeLarge: "51–200 people", sizeEnterprise: "200+ people", interest: "What would you like help with?", interestPlaceholder: "Select", interestMonitoring: "Service monitoring", interestIncidents: "Incident correlation", interestRootCause: "Root cause investigation", interestOther: "Other", details: "Anything else? (optional)", detailsPlaceholder: "Tell us briefly about your services or current process.", submit: "Prepare email request", privacy: "The form opens a draft in your email app. You must send the email to submit the request.", noEmail: "The request address is not configured yet. Please try again later.", composed: "Your email app is open. Send the prepared message to submit your request.", sendError: "Your email app could not be opened. Please check your device's email settings.", language: "Language",
  },
} as const;
const t = computed(() => copy[props.locale]);
const requestedInterest = new URLSearchParams(window.location.search).get("interest");
const form = reactive({ first: "", last: "", email: "", phone: "", country: "", company: "", size: "", interest: ["monitoring", "incidents", "root_cause"].includes(requestedInterest ?? "") ? requestedInterest! : "", details: "" });
const feedback = ref<"" | "noEmail" | "composed" | "sendError">("");
const contactEmail = import.meta.env.VITE_CONTACT_EMAIL?.trim() ?? "";

function changeLocale(event: Event) {
  const value = (event.target as HTMLSelectElement).value;
  if (value === "tr" || value === "en") emit("change-locale", value);
}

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
  <div :class="{ dark: theme === 'dark' }" class="min-h-screen bg-[#fafbf7] font-sans text-[#173b30] dark:bg-[#0b100d] dark:text-[#f1f7ef]">
    <header class="border-b border-[#d5e2d7] dark:border-[#2b3e30]">
      <div class="mx-auto flex min-h-20 w-[calc(100%-36px)] max-w-[1380px] flex-wrap items-center gap-4 py-3 sm:w-[calc(100%-72px)]">
        <a href="/" class="mr-auto text-[28px] font-extrabold leading-none tracking-[-.075em]">sentinel<span class="text-[#288361] dark:text-[#8ce2a8]">AI</span></a>
        <ThemeToggle :theme="theme" :locale="locale" @toggle="emit('toggle-theme')" />
        <label class="sr-only" for="contact-locale">{{ t.language }}</label>
        <select id="contact-locale" :value="locale" class="min-h-10 rounded-lg border border-[#a9c4b3] bg-white dark:border-[#668d72] dark:bg-[#0b100d] px-3 text-sm text-[#173b30] dark:text-[#f1f7ef]" @change="changeLocale"><option value="tr">Türkçe</option><option value="en">English</option></select>
        <a href="/login" class="text-sm font-semibold text-[#155d45] dark:text-[#cce9d3] underline underline-offset-4 hover:text-[#0c8153]">{{ t.login }}</a>
      </div>
    </header>
    <main class="mx-auto grid w-[calc(100%-36px)] max-w-[1380px] gap-9 py-12 sm:w-[calc(100%-72px)] lg:grid-cols-[.95fr_1.05fr] lg:gap-16 lg:py-20">
      <section class="lg:pt-10" aria-labelledby="contact-title">
        <a href="/" class="text-sm font-semibold text-[#126a4c] dark:text-[#a5e7b4] hover:underline">← {{ t.back }}</a>
        <p class="mt-16 text-[11px] font-extrabold tracking-[.17em] text-[#288361] dark:text-[#8ce2a8] lg:mt-20">{{ t.kicker }}</p>
        <h1 id="contact-title" class="mt-6 max-w-[680px] font-serif text-[clamp(42px,5vw,76px)] leading-[1.08] tracking-[-.06em]">{{ t.title }}</h1>
        <p class="mt-8 max-w-[600px] text-base leading-[1.8] text-[#4d6659] dark:text-[#c0d2c5] sm:text-lg">{{ t.body }}</p>
        <p class="mt-8 max-w-[560px] border-l-2 border-[#8ce2a8] dark:border-[#8ce2a8] pl-5 text-sm leading-relaxed text-[#65796b] dark:text-[#a7bdab]">{{ t.note }}</p>
      </section>
      <section class="rounded-xl border border-[#d5e2d7] bg-[#f3f7f3] dark:border-[#344a39] dark:bg-[#17231a] p-6 sm:p-9 lg:p-12" aria-labelledby="form-title">
        <h2 id="form-title" class="font-serif text-[clamp(32px,3vw,45px)] tracking-[-.045em]">{{ t.formTitle }}</h2>
        <p class="mt-3 max-w-[530px] text-sm leading-relaxed text-[#607569] dark:text-[#b7cbbb]">{{ t.formBody }}</p>
        <form class="mt-9 grid gap-5 sm:grid-cols-2" @submit.prevent="submit">
          <label class="grid gap-2 text-sm font-semibold">{{ t.first }} *<input v-model.trim="form.first" required autocomplete="given-name" maxlength="100" class="min-h-12 rounded-md border border-[#a9c4b3] bg-white dark:border-[#668d72] dark:bg-[#0b100d] px-3 text-[#173b30] dark:text-[#f1f7ef] focus:border-[#a5e7b4] focus:outline-none" /></label>
          <label class="grid gap-2 text-sm font-semibold">{{ t.last }} *<input v-model.trim="form.last" required autocomplete="family-name" maxlength="100" class="min-h-12 rounded-md border border-[#a9c4b3] bg-white dark:border-[#668d72] dark:bg-[#0b100d] px-3 text-[#173b30] dark:text-[#f1f7ef] focus:border-[#a5e7b4] focus:outline-none" /></label>
          <label class="grid gap-2 text-sm font-semibold sm:col-span-2">{{ t.email }} *<input v-model.trim="form.email" required type="email" autocomplete="email" maxlength="254" placeholder="name@example.com" class="min-h-12 rounded-md border border-[#a9c4b3] bg-white dark:border-[#668d72] dark:bg-[#0b100d] px-3 text-[#173b30] placeholder:text-[#879a8c] focus:border-[#a5e7b4] focus:outline-none" /></label>
          <label class="grid gap-2 text-sm font-semibold">{{ t.phone }}<input v-model.trim="form.phone" type="tel" autocomplete="tel" maxlength="40" class="min-h-12 rounded-md border border-[#a9c4b3] bg-white dark:border-[#668d72] dark:bg-[#0b100d] px-3 text-[#173b30] dark:text-[#f1f7ef] focus:border-[#a5e7b4] focus:outline-none" /></label>
          <label class="grid gap-2 text-sm font-semibold">{{ t.country }} *<input v-model.trim="form.country" required autocomplete="country-name" maxlength="100" class="min-h-12 rounded-md border border-[#a9c4b3] bg-white dark:border-[#668d72] dark:bg-[#0b100d] px-3 text-[#173b30] dark:text-[#f1f7ef] focus:border-[#a5e7b4] focus:outline-none" /></label>
          <label class="grid gap-2 text-sm font-semibold">{{ t.company }} *<input v-model.trim="form.company" required autocomplete="organization" maxlength="150" class="min-h-12 rounded-md border border-[#a9c4b3] bg-white dark:border-[#668d72] dark:bg-[#0b100d] px-3 text-[#173b30] dark:text-[#f1f7ef] focus:border-[#a5e7b4] focus:outline-none" /></label>
          <label class="grid gap-2 text-sm font-semibold">{{ t.size }} *<select v-model="form.size" required class="min-h-12 rounded-md border border-[#a9c4b3] bg-white dark:border-[#668d72] dark:bg-[#0b100d] px-3 text-[#173b30] dark:text-[#f1f7ef] focus:border-[#a5e7b4] focus:outline-none"><option disabled value="">{{ t.sizePlaceholder }}</option><option value="1–10">{{ t.sizeSmall }}</option><option value="11–50">{{ t.sizeMedium }}</option><option value="51–200">{{ t.sizeLarge }}</option><option value="200+">{{ t.sizeEnterprise }}</option></select></label>
          <label class="grid gap-2 text-sm font-semibold">{{ t.interest }} *<select v-model="form.interest" required class="min-h-12 rounded-md border border-[#a9c4b3] bg-white dark:border-[#668d72] dark:bg-[#0b100d] px-3 text-[#173b30] dark:text-[#f1f7ef] focus:border-[#a5e7b4] focus:outline-none"><option disabled value="">{{ t.interestPlaceholder }}</option><option value="monitoring">{{ t.interestMonitoring }}</option><option value="incidents">{{ t.interestIncidents }}</option><option value="root_cause">{{ t.interestRootCause }}</option><option value="other">{{ t.interestOther }}</option></select></label>
          <label class="grid gap-2 text-sm font-semibold sm:col-span-2">{{ t.details }}<textarea v-model.trim="form.details" :placeholder="t.detailsPlaceholder" maxlength="1000" rows="4" class="rounded-md border border-[#a9c4b3] bg-white dark:border-[#668d72] dark:bg-[#0b100d] p-3 text-[#173b30] dark:text-[#f1f7ef] placeholder:text-[#879a8c] focus:border-[#a5e7b4] focus:outline-none"></textarea></label>
          <div class="sm:col-span-2"><button type="submit" class="min-h-12 rounded-lg bg-[#126a4c] px-6 text-sm font-bold text-white dark:bg-[#a5e7b4] dark:text-[#102418] hover:bg-[#0c543c] focus-visible:outline-3 focus-visible:outline-amber-400">{{ t.submit }}</button><p class="mt-3 text-xs text-[#65796b] dark:text-[#a7bdab]">{{ t.privacy }}</p><p v-if="feedback" class="mt-4 text-sm" :class="feedback === 'composed' ? 'text-[#126a4c] dark:text-[#a5e7b4]' : 'text-[#8a3b30] dark:text-[#f6c6a2]'" role="status">{{ t[feedback] }}</p></div>
        </form>
      </section>
    </main>
  </div>
</template>
