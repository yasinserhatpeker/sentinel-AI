<script setup lang="ts">
// Routes own every screen: public pages, login and the dashboard (see router/index.ts).
import { watchEffect } from "vue";
import { useRoute } from "vue-router";

import AuthTransition from "./components/shared/AuthTransition.vue";
import ToastHost from "./components/shared/ToastHost.vue";
import { usePublicPreferences } from "./composables/public-preferences";

const route = useRoute();
const PAGE_FADE_MS = { enter: 320, leave: 120 };

// Between the old screen fading out and the new one fading in, <html> shows through.
// Paint it in the destination's base colour so the crossfade never passes through white.
const { theme } = usePublicPreferences();
watchEffect(() => {
  const root = document.documentElement;
  root.dataset.stage = route.name === "login" ? "login" : theme.value;
});
</script>

<template>
  <!-- Keyed by the top-level screen, so dashboard sections do not remount the layout.
       The old screen fades out first, then the new one fades in (see base.css). -->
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
  <ToastHost />
</template>
