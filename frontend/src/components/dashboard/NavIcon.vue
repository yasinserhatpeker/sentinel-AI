<script setup lang="ts">
import type { NavKey } from "../../i18n/nav";

/* Sixteen-pixel line icons drawn for the side menu (spec dashboard-ui-refresh). Decorative: the label names the item. */
defineProps<{ name: NavKey | "upgrade" }>();

const paths: Record<NavKey | "upgrade", string[]> = {
  home: ["M4 21V4", "M4 4h11l-2 4 2 4H4"],
  overview: ["M3 13h4l3-8 4 14 3-6h4"],
  service: ["M4 4h16v6H4z", "M4 14h16v6H4z", "M8 7h.01", "M8 17h.01"],
  incidents: ["M12 3 2 20h20L12 3Z", "M12 10v4", "M12 17h.01"],
  notifications: ["M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9", "M10.3 21a1.94 1.94 0 0 0 3.4 0"],
  experiments: ["M9 3h6", "M10 3v6L4.5 18.5A1.6 1.6 0 0 0 5.9 21h12.2a1.6 1.6 0 0 0 1.4-2.5L14 9V3", "M7 15h10"],
  setup: ["M9 2v6", "M15 2v6", "M6 8h12v3a6 6 0 0 1-12 0V8Z", "M12 17v5"],
  team: ["M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z", "M2 21c1-3.5 3.8-5.5 7-5.5s6 2 7 5.5", "M16 3.5a4 4 0 0 1 0 7.5", "M18.5 15.5c1.6.8 2.8 2.6 3.5 5.5"],
  history: ["M3 12a9 9 0 1 0 3-6.7L3 8", "M3 3v5h5", "M12 7v5l3 2"],
  settings: ["M4 6h10", "M18 6h2", "M16 4v4", "M4 12h4", "M12 12h8", "M10 10v4", "M4 18h12", "M20 18h0", "M18 16v4"],
  upgrade: ["M12 19V5", "M5 12l7-7 7 7"],
};
</script>

<template>
  <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
    <path v-for="d in paths[name]" :key="d" :d="d" />
  </svg>
</template>
