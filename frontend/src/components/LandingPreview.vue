<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from "vue";

const props = defineProps<{ locale: "tr" | "en" }>();
const copy = {
  tr: {
    label: "SentinelAI ürün önizlemesi", overview: "Genel durum", incidents: "Olaylar", investigation: "İnceleme", service: "Servis", status: "Durum", p95: "p95 süre", errors: "Hata oranı", before: "Önceki", now: "Şimdi", timeline: "Olay akışı", detected: "Gecikme saptandı", linked: "İlişkili ölçümler eklendi", reviewing: "İnceleme sürüyor",
    serviceState: "Servis durumu", normal: "Normal", attention: "İncelenmeli", recentEvent: "Son olay", latency: "Yanıt süresi yükseldi",
    incidentSummary: "inventory-api yanıt süresi ve veritabanı sorgu süresi aynı dönemde arttı.", affected: "Etkilenen servis", related: "İlişkili ölçüm", database: "Veritabanı sorguları", evidence: "Kararın dayandığı ölçümler", responseTime: "Yanıt süresi", queryTime: "Sorgu süresi", increased: "Önceki döneme göre yükseldi",
    suggestion: "İnceleme önerisi", suggestionBody: "Önce yavaş sorguları ve aynı dönemdeki servis kayıtlarını karşılaştırın.",
  },
  en: {
    label: "SentinelAI product preview", overview: "Overview", incidents: "Incidents", investigation: "Investigation", service: "Service", status: "Status", p95: "p95 latency", errors: "Error rate", before: "Before", now: "Now", timeline: "Incident timeline", detected: "Slowdown detected", linked: "Related measurements added", reviewing: "Investigation in progress",
    serviceState: "Service status", normal: "Normal", attention: "Needs review", recentEvent: "Latest incident", latency: "Response time increased",
    incidentSummary: "inventory-api response time and database query time increased in the same period.", affected: "Affected service", related: "Related measurement", database: "Database queries", evidence: "Measurements behind the decision", responseTime: "Response time", queryTime: "Query time", increased: "Higher than the previous period",
    suggestion: "Suggested check", suggestionBody: "Compare slow queries with service records from the same period.",
  },
} as const;
const t = computed(() => copy[props.locale]);
const active = ref(0);
const reduced = ref(false);
const visible = ref(true);
const preview = ref<HTMLElement | null>(null);
let timer: number | undefined;
let observer: IntersectionObserver | undefined;
let reducedMotion: MediaQueryList | undefined;

function schedule() {
  if (timer !== undefined) window.clearTimeout(timer);
  timer = undefined;
  if (!visible.value || document.hidden || reduced.value) return;
  timer = window.setTimeout(() => {
    active.value = (active.value + 1) % 3;
    schedule();
  }, 6000);
}

function onVisibilityChange() {
  schedule();
}

function onMotionChange(event: MediaQueryListEvent) {
  reduced.value = event.matches;
  schedule();
}

onMounted(() => {
  reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  reduced.value = reducedMotion.matches;
  reducedMotion.addEventListener("change", onMotionChange);
  document.addEventListener("visibilitychange", onVisibilityChange);
  if (preview.value && "IntersectionObserver" in window) {
    observer = new IntersectionObserver(([entry]) => { visible.value = entry?.isIntersecting ?? false; schedule(); }, { threshold: 0.2 });
    observer.observe(preview.value);
  }
  schedule();
});
onUnmounted(() => {
  if (timer !== undefined) window.clearTimeout(timer);
  observer?.disconnect();
  reducedMotion?.removeEventListener("change", onMotionChange);
  document.removeEventListener("visibilitychange", onVisibilityChange);
});
</script>

<template>
  <div ref="preview" class="min-w-0" role="group" :aria-label="t.label">
    <div class="relative overflow-hidden rounded-[18px] border border-[#b8d0c1] bg-[#f4f7f3] text-[#1c4536] shadow-[0_24px_56px_rgba(13,54,40,.13)]">
      <div class="grid min-h-[440px] grid-cols-1 sm:grid-cols-[115px_1fr]">
        <div class="hidden flex-col gap-1 border-r border-[#e1eae2] bg-white p-3 text-xs sm:flex">
          <span v-for="(name, index) in [t.overview, t.incidents, t.investigation]" :key="index" class="rounded px-3 py-2 text-left transition-colors duration-500" :class="active === index ? 'bg-[#e0f0e5] font-semibold text-[#176747]' : 'text-[#617b6a]'">{{ name }}</span>
        </div>
        <div class="min-w-0 p-5 sm:p-6">
          <Transition name="preview-change" mode="out-in">
            <div v-if="active === 0" key="overview" class="min-h-[390px]">
              <h2 class="preview-stagger text-[24px] font-semibold tracking-[-.04em]">{{ t.serviceState }}</h2>
              <div class="preview-stagger mt-5 grid grid-cols-2 gap-2.5" style="--delay: .16s"><div class="rounded-lg border border-[#d9e8dc] bg-white p-3"><strong class="text-2xl text-[#177551]">2</strong><p class="text-[11px] text-[#667e70]">{{ t.normal }}</p></div><div class="rounded-lg border border-[#eadfc7] bg-[#fffaf0] p-3"><strong class="text-2xl text-[#986a25]">1</strong><p class="text-[11px] text-[#806d4d]">{{ t.attention }}</p></div></div>
              <div class="mt-4 overflow-hidden rounded-lg border border-[#d9e8dc] bg-white text-[11px]"><div class="grid grid-cols-[1fr_80px_55px] gap-2 border-b border-[#e5ede7] bg-[#f9fbf8] px-3 py-2 text-[10px] font-semibold text-[#6a8171] sm:grid-cols-[1fr_80px_60px_42px]"><span>{{ t.service }}</span><span>{{ t.status }}</span><span class="text-right">{{ t.p95 }}</span><span class="hidden text-right sm:block">{{ t.errors }}</span></div><div v-for="(row, index) in [{ name: 'orders-api', latency: '82 ms', errors: '0%' }, { name: 'inventory-api', latency: '418 ms', errors: '2.4%' }, { name: 'payments-api', latency: '96 ms', errors: '0%' }]" :key="row.name" class="preview-stagger grid grid-cols-[1fr_80px_55px] items-center gap-2 border-b border-[#edf1ed] px-3 py-3 last:border-0 sm:grid-cols-[1fr_80px_60px_42px]" :class="{ 'preview-alert': index === 1 }" :style="{ '--delay': `${.25 + index * .1}s` }"><span class="truncate font-semibold">{{ row.name }}</span><span class="w-fit rounded-full px-2 py-1 text-[10px]" :class="index === 1 ? 'bg-[#fbefd7] text-[#855b1d]' : 'bg-[#e5f3e9] text-[#246949]'">{{ index === 1 ? t.attention : t.normal }}</span><span class="text-right tabular-nums">{{ row.latency }}</span><span class="hidden text-right tabular-nums sm:block">{{ row.errors }}</span></div></div>
              <p class="preview-stagger mt-4 rounded-md bg-[#fff5e2] px-3 py-2.5 text-[11px] leading-snug text-[#795a28]" style="--delay: .6s">{{ t.recentEvent }} · inventory-api · {{ t.latency }}</p>
            </div>
            <div v-else-if="active === 1" key="incident" class="min-h-[390px]">
              <div class="preview-stagger flex flex-wrap items-start justify-between gap-2"><h2 class="max-w-[290px] text-[24px] font-semibold leading-tight tracking-[-.04em]">{{ t.latency }}</h2><span class="rounded-full bg-[#fbefd7] px-2.5 py-1 text-[10px] text-[#855b1d]">{{ t.attention }}</span></div>
              <p class="preview-stagger mt-3 text-xs leading-relaxed text-[#5b7564]" style="--delay: .2s">{{ t.incidentSummary }}</p>
              <div class="mt-5 grid grid-cols-2 gap-2.5"><div class="preview-stagger rounded-lg border border-[#d9e8dc] bg-white p-3" style="--delay: .28s"><p class="text-[10px] text-[#657e6f]">{{ t.affected }}</p><strong class="mt-2 block text-xs">inventory-api</strong></div><div class="preview-stagger rounded-lg border border-[#d9e8dc] bg-white p-3" style="--delay: .36s"><p class="text-[10px] text-[#657e6f]">{{ t.related }}</p><strong class="mt-2 block text-xs">{{ t.database }}</strong></div></div>
              <div class="preview-stagger mt-4 rounded-lg border border-[#d9e8dc] bg-white p-3.5" style="--delay: .43s"><h3 class="text-xs font-semibold">{{ t.timeline }}</h3><ol class="mt-3 space-y-2.5 border-l border-[#b7d4c1] pl-3 text-[11px]"><li class="flex justify-between gap-2"><span>{{ t.detected }}</span><time class="tabular-nums text-[#6c8274]">16:30</time></li><li class="flex justify-between gap-2"><span>{{ t.linked }}</span><time class="tabular-nums text-[#6c8274]">16:31</time></li><li class="flex justify-between gap-2 font-medium text-[#146b4c]"><span>{{ t.reviewing }}</span><time class="tabular-nums">16:35</time></li></ol></div>
            </div>
            <div v-else key="investigation" class="min-h-[390px]">
              <h2 class="preview-stagger text-[23px] font-semibold leading-tight tracking-[-.04em]">{{ t.evidence }}</h2>
              <p class="preview-stagger mt-2 text-[11px] text-[#6a8171]" style="--delay: .12s">{{ t.increased }}</p>
              <div class="mt-4 space-y-2.5"><div v-for="(row, index) in [{ label: t.responseTime, before: '84 ms', now: '418 ms', width: '85%' }, { label: t.queryTime, before: '36 ms', now: '142 ms', width: '70%' }]" :key="row.label" class="preview-stagger rounded-lg border border-[#d9e8dc] bg-white px-3.5 py-3" :style="{ '--delay': `${.2 + index * .12}s` }"><div class="flex justify-between gap-2 text-xs"><strong>{{ row.label }}</strong><span class="font-semibold tabular-nums text-[#976624]">{{ row.now }}</span></div><div class="mt-2 h-1.5 overflow-hidden rounded-full bg-[#e6efe8]"><div class="preview-bar h-full rounded-full bg-[#d59b46]" :style="{ width: row.width }"></div></div><p class="mt-2 text-[10px] text-[#6c8274]">{{ t.before }} {{ row.before }} · {{ t.now }} {{ row.now }}</p></div></div>
              <div class="preview-stagger mt-4 border-l-[3px] border-[#21875d] bg-[#eaf4ed] p-3.5" style="--delay: .4s"><strong class="text-xs">{{ t.suggestion }}</strong><p class="mt-1 text-[11px] leading-relaxed text-[#496a56]">{{ t.suggestionBody }}</p></div>
              <div class="preview-stagger mt-4 flex justify-between gap-2 rounded-lg border border-[#d9e8dc] bg-white px-3.5 py-3 text-[11px]" style="--delay: .5s"><span>{{ t.related }}</span><strong>inventory-api → {{ t.database }}</strong></div>
            </div>
          </Transition>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.preview-alert { animation: preview-alert 2.6s ease-in-out infinite; }
@keyframes preview-alert { 50% { background: #fbf8ed; box-shadow: inset 3px 0 #d4a152; } }
.preview-change-enter-active, .preview-change-leave-active { transition: opacity .52s ease, transform .52s ease; }
.preview-change-enter-from { opacity: 0; transform: translateX(32px) scale(.98); }
.preview-change-leave-to { opacity: 0; transform: translateX(-32px) scale(.98); }
.preview-change-enter-active .preview-stagger { animation: preview-item-enter .5s both; animation-delay: var(--delay, .12s); }
.preview-change-enter-active .preview-bar { animation: preview-bar-enter .7s both; animation-delay: .4s; transform-origin: left; }
@keyframes preview-item-enter { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: translateY(0); } }
@keyframes preview-bar-enter { from { transform: scaleX(.1); } to { transform: scaleX(1); } }
@media (prefers-reduced-motion: reduce) {
  .preview-change-enter-active, .preview-change-leave-active { transition: none; }
  .preview-change-enter-active .preview-stagger, .preview-change-enter-active .preview-bar, .preview-alert { animation: none; }
}
</style>
