<script setup lang="ts">
import BrandMark from "../components/shared/BrandMark.vue";
import { watchEffect } from "vue";

import { defineCopy } from "../i18n";

const copy = defineCopy({
  tr: { title: "Sayfa bulunamadı", heading: "Bu sayfa bulunamadı", body: "Bağlantı eski olabilir ya da adres yanlış yazılmış olabilir.", back: "Ana sayfaya dön" },
  en: { title: "Page not found", heading: "This page wasn't found", body: "The link may be out of date, or the address may have a typo.", back: "Back to home" },
});
watchEffect(() => { document.title = `SentinelAI · ${copy().title}`; });
</script>

<template>
  <main class="grid min-h-screen place-items-center bg-surface p-6 text-center">
    <section class="grid max-w-md gap-4">
      <BrandMark class="mx-auto text-heading" :size="44" />
      <h1 class="m-0 text-2xl font-bold text-heading">{{ copy().heading }}</h1>
      <p class="m-0 text-muted">{{ copy().body }}</p>
      <RouterLink to="/" class="font-semibold text-link">{{ copy().back }}</RouterLink>
    </section>
  </main>
</template>
