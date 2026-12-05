<script setup lang="ts">
// Routes own every screen: public pages, login and the dashboard (see router/index.ts).
import { useRoute } from "vue-router";

import AuthTransition from "./components/shared/AuthTransition.vue";

const route = useRoute();
const PAGE_FADE_MS = 320;
</script>

<template>
  <!-- Keyed by the top-level screen, so dashboard sections do not remount the layout.
       The old screen stays underneath while the new one fades in: no empty frame. -->
  <div class="page-stage">
    <RouterView v-slot="{ Component }">
      <Transition name="page" :duration="PAGE_FADE_MS">
        <div :key="route.matched[0]?.path ?? route.path" class="page">
          <component :is="Component" />
        </div>
      </Transition>
    </RouterView>
  </div>
  <AuthTransition />
</template>
