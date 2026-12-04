<script setup lang="ts">
// Routes own every screen: public pages, login and the dashboard (see router/index.ts).
import AuthTransition from "./components/AuthTransition.vue";
</script>

<template>
  <RouterView />
  <AuthTransition />
</template>
