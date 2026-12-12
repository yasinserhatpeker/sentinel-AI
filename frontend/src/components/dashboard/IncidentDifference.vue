<script setup lang="ts">
import { defineCopy } from "../../i18n";
import { ref, watch } from "vue";

import { differenceSentence } from "../../incidents/evidence-copy";
import { getIncidentDifference } from "../../incidents/service";
import type { IncidentDetail, IncidentDifferenceResponse } from "../../incidents/types";
import { createLatestGate, errorCode } from "../../stores/request-state";
import { useSessionStore } from "../../stores/session";
import LoadingSkeleton from "../shared/LoadingSkeleton.vue";

// "What is different": the incident's slow or failing records against the hour before it
// (spec incident-page-evidence AC3, AC4). Loaded on its own so the detail stays fast.
const props = defineProps<{ incident: IncidentDetail }>();
const session = useSessionStore();
const gate = createLatestGate();

const copy = defineCopy({
  tr: {
    title: "Ne farklı",
    note: "Olay sırasındaki yavaş ya da hatalı istekler, olaydan önceki bir saatteki isteklerle karşılaştırılır.",
    loading: "Karşılaştırma hazırlanıyor",
    error: (code: string) => `Karşılaştırma yüklenemedi (${code}).`,
    gone: "Bu olayın istek kayıtları artık saklanmıyor, bu yüzden karşılaştırma yapılamıyor.",
    shortIncident: "Olay sırasında karşılaştırma yapacak kadar istek kaydı yok.",
    shortNormal: "Olaydan önceki saatte karşılaştırma yapacak kadar istek kaydı yok.",
    nothing: "Yavaş ya da hatalı isteklerde öne çıkan bir sürüm, kayıt türü ya da servis yok.",
  },
  en: {
    title: "What is different",
    note: "Slow or failing requests during the incident are compared with the requests in the hour before it.",
    loading: "Preparing the comparison",
    error: (code: string) => `Couldn't load the comparison (${code}).`,
    gone: "The request records of this incident are no longer kept, so there is nothing to compare.",
    shortIncident: "There are not enough request records during the incident to compare.",
    shortNormal: "There are not enough request records in the hour before the incident to compare.",
    nothing: "No release, record type or service stands out among the slow or failing requests.",
  },
});

const loading = ref(false);
const error = ref("");
const data = ref<IncidentDifferenceResponse | null>(null);

async function load() {
  const ticket = gate.next();
  loading.value = true;
  error.value = "";
  data.value = null;
  try {
    const response = await session.withFreshAccess((token) => getIncidentDifference(token, props.incident.id, "*"));
    if (gate.isCurrent(ticket)) data.value = response;
  } catch (cause) {
    if (gate.isCurrent(ticket)) error.value = errorCode(cause);
  } finally {
    if (gate.isCurrent(ticket)) loading.value = false;
  }
}

watch(() => props.incident.id, () => { void load(); }, { immediate: true });
</script>

<template>
  <div class="incident-sub incident-difference" aria-live="polite">
    <h4 class="incident-sub-title">{{ copy().title }}</h4>
    <LoadingSkeleton v-if="loading" variant="lines" :lines="2" :label="copy().loading" />
    <p v-else-if="error" class="dash-note" role="alert">{{ copy().error(error) }}</p>
    <template v-else-if="data">
      <p v-if="!data.retained" class="dash-note">{{ copy().gone }}</p>
      <p v-else-if="data.short_window === 'incident'" class="dash-note">{{ copy().shortIncident }}</p>
      <p v-else-if="data.short_window === 'normal'" class="dash-note">{{ copy().shortNormal }}</p>
      <p v-else-if="!data.rows.length" class="dash-note">{{ copy().nothing }}</p>
      <template v-else>
        <ul class="difference-rows">
          <li v-for="row in data.rows" :key="`${row.dimension}-${row.value}`">
            <span class="difference-bar" aria-hidden="true"><i :style="{ width: `${Math.round(row.incident_share * 100)}%` }" /><b :style="{ width: `${Math.round(row.normal_share * 100)}%` }" /></span>
            <span>{{ differenceSentence(row) }}</span>
          </li>
        </ul>
        <p class="dash-note">{{ copy().note }}</p>
      </template>
    </template>
  </div>
</template>

<style scoped>
.difference-rows { display: grid; gap: 10px; margin: 0 0 8px; padding: 0; list-style: none; font-size: var(--text-base); line-height: 1.5; }
.difference-rows li { display: grid; grid-template-columns: 96px minmax(0, 1fr); align-items: center; gap: 14px; }
/* Top bar: share now, in the "outside normal" colour. Lower bar: share before, muted. */
.difference-bar { display: grid; gap: 3px; }
.difference-bar i, .difference-bar b { display: block; height: 4px; min-width: 2px; border-radius: 999px; }
.difference-bar i { background: var(--color-brand); }
.difference-bar b { background: color-mix(in srgb, var(--color-muted) 55%, transparent); }
</style>
