<script setup lang="ts">
import { onMounted } from "vue";
import { useRouter } from "vue-router";

import SystemOverview from "../components/SystemOverview.vue";
import { useOverviewStore } from "../stores/overview";

const router = useRouter();
const overview = useOverviewStore();
onMounted(() => { void overview.load(); });
</script>

<template>
  <SystemOverview
    :overview="overview.data"
    :loading="overview.loading"
    :error="overview.error"
    @refresh="overview.load"
    @inspect-service="(service) => router.push({ name: 'service', params: { name: service } })"
    @inspect-incidents="router.push('/olaylar')"
  />
</template>
