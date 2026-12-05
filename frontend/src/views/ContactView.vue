<script setup lang="ts">
import { watch } from "vue";

import ContactPage from "../components/public/ContactPage.vue";
import { setPublicMetadata, usePublicPreferences } from "../composables/public-preferences";

const { locale, theme, toggleTheme } = usePublicPreferences();
watch(locale, (value) => setPublicMetadata("contact", value), { immediate: true });
</script>

<template>
  <ContactPage :locale="locale" :theme="theme" @change-locale="locale = $event" @toggle-theme="toggleTheme" />
</template>
