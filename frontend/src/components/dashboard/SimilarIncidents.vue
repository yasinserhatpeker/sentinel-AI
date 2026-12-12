<script setup lang="ts">
import { defineCopy, intlLocale } from "../../i18n";
import { ref, watch } from "vue";

import { similarSummary } from "../../incidents/evidence-copy";
import { getSimilarIncidents } from "../../incidents/service";
import type { IncidentDetail, SimilarIncident } from "../../incidents/types";
import { createLatestGate, errorCode } from "../../stores/request-state";
import { useSessionStore } from "../../stores/session";
import LoadingSkeleton from "../shared/LoadingSkeleton.vue";

// Earlier incidents that started in the same service on the same measurement (spec incident-page-evidence AC5).
const props = defineProps<{ incident: IncidentDetail }>();
const session = useSessionStore();
const gate = createLatestGate();

const copy = defineCopy({
  tr: {
    title: "Benzer geçmiş olaylar",
    loading: "Benzer olaylar aranıyor",
    error: (code: string) => `Benzer olaylar yüklenemedi (${code}).`,
    none: (service: string) => `${service} servisinde aynı şekilde başlamış daha önceki bir olay yok.`,
  },
  en: {
    title: "Similar past incidents",
    loading: "Looking for similar incidents",
    error: (code: string) => `Couldn't load similar incidents (${code}).`,
    none: (service: string) => `No earlier incident in ${service} started the same way.`,
  },
});

const day = (value: string) => new Date(value).toLocaleString(intlLocale(), { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

const loading = ref(false);
const error = ref("");
const items = ref<SimilarIncident[] | null>(null);

async function load() {
  const ticket = gate.next();
  loading.value = true;
  error.value = "";
  items.value = null;
  try {
    const response = await session.withFreshAccess((token) => getSimilarIncidents(token, props.incident.id, "*"));
    if (gate.isCurrent(ticket)) items.value = response.incidents;
  } catch (cause) {
    if (gate.isCurrent(ticket)) error.value = errorCode(cause);
  } finally {
    if (gate.isCurrent(ticket)) loading.value = false;
  }
}

watch(() => props.incident.id, () => { void load(); }, { immediate: true });
</script>

<template>
  <div class="incident-sub incident-similar">
    <h4 class="incident-sub-title">{{ copy().title }}</h4>
    <LoadingSkeleton v-if="loading" variant="lines" :lines="2" :label="copy().loading" />
    <p v-else-if="error" class="dash-note" role="alert">{{ copy().error(error) }}</p>
    <p v-else-if="items && !items.length" class="dash-note">{{ copy().none(incident.root_service) }}</p>
    <template v-else-if="items">
      <RouterLink v-for="item in items" :key="item.id" class="similar-row" :to="{ name: 'incidents', params: { id: item.id } }">
        <strong>{{ day(item.started_at) }}</strong><span>{{ similarSummary(item) }}</span><span class="dash-arrow" aria-hidden="true">→</span>
      </RouterLink>
    </template>
  </div>
</template>

<style scoped>
.similar-row { display: grid; grid-template-columns: minmax(120px, auto) minmax(0, 1fr) auto; align-items: center; gap: 14px; padding: 10px 8px; border-bottom: 1px solid var(--color-line); color: var(--color-ink); text-decoration: none; }
@media (hover: hover) { .similar-row:hover { background: var(--color-surface-alt); } }
.similar-row span { color: var(--color-muted); font-size: var(--text-base); }
</style>
