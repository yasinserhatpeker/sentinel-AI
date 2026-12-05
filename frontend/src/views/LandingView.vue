<script setup lang="ts">
import { watch } from "vue";

import LandingPage from "../components/public/LandingPage.vue";
import { setPublicMetadata, usePublicPreferences } from "../composables/public-preferences";

const { locale, theme, toggleTheme } = usePublicPreferences();
watch(locale, (value) => setPublicMetadata("landing", value), { immediate: true });
</script>

<template>
  <LandingPage :locale="locale" :theme="theme" @change-locale="locale = $event" @toggle-theme="toggleTheme" />
</template>
