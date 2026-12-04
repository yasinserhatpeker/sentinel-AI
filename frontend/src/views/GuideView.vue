<script setup lang="ts">
import { onMounted } from "vue";
import { useRouter } from "vue-router";

import HomeDashboard from "../components/HomeDashboard.vue";
import { useOverviewStore } from "../stores/overview";

const router = useRouter();
const overview = useOverviewStore();
const destinations = { overview: "/genel-durum", service: "/servisler", incidents: "/olaylar" } as const;
onMounted(() => { void overview.load(); });
</script>

<template>
  <HomeDashboard :overview="overview.data" :loading="overview.loading" :error="overview.error" @navigate="(view) => router.push(destinations[view])" />
</template>
