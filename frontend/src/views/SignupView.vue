<script setup lang="ts">
import { watch } from "vue";

import SignupPage from "../components/public/SignupPage.vue";
import { setPublicMetadata, usePublicPreferences } from "../composables/public-preferences";

const { locale, theme, toggleTheme } = usePublicPreferences();
watch(locale, (value) => setPublicMetadata("signup", value), { immediate: true });
</script>

<template>
  <SignupPage :locale="locale" :theme="theme" @change-locale="locale = $event" @toggle-theme="toggleTheme" />
</template>
