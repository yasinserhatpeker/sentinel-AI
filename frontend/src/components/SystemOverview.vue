<script setup lang="ts">
import { computed } from "vue";

import type { OverviewService, SystemOverviewResponse } from "../telemetry/types";
import LoadingSkeleton from "./LoadingSkeleton.vue";

const props = defineProps<{
  overview: SystemOverviewResponse | null;
  loading: boolean;
  error: string;
}>();

const emit = defineEmits<{
  refresh: [];
  inspectService: [service: string];
  inspectIncidents: [];
}>();

const dependencyServices = computed(() => {
  const names = props.overview?.dependencies.flatMap(([source, target]) => [source, target]) ?? [];
  return [...new Set(names)];
});

function number(value: number | null, suffix = "", digits = 0) {
  return value === null ? "—" : `${value.toFixed(digits)}${suffix}`;
}

/** Unknown is not zero: until the overview arrives, counters show a dash. */
function count(value: number | null | undefined) {
  return value === undefined || value === null ? "—" : String(value);
}

function statusLabel(status: OverviewService["status"]) {
  return { healthy: "Son ölçümde sorun görülmedi.", degraded: "Son ölçümde sorun görüldü.", unknown: "Güncel ölçüm bulunmuyor." }[status];
}

function severityLabel(severity: NonNullable<OverviewService["anomaly"]>["severity"]) {
  return { normal: "Normal", warning: "Uyarı", critical: "Kritik" }[severity];
}

function windowLabel(value: string | null) {
  if (!value) return "Son ölçüm yok";
  return `Son ölçüm ${new Date(value).toLocaleString("tr-TR", { hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit" })}`;
}
</script>

<template>
  <section class="grid gap-4" aria-label="Tüm mikroservislerin sistem özeti">
    <div class="flex flex-wrap items-center justify-between gap-4 border-b border-line pb-4">
      <div class="flex flex-wrap items-center gap-x-5 gap-y-2 text-[13px] text-muted">
        <strong class="text-[16px] text-ink">{{ count(overview?.services.length) }} servis izleniyor</strong>
        <span><b class="text-[#176f52]">{{ count(overview?.healthy_service_count) }}</b> sağlıklı</span>
        <span><b class="text-[#9a4c3d]">{{ count(overview?.degraded_service_count) }}</b> sorun görülen</span>
        <span><b class="text-[#946c25]">{{ count(overview?.unknown_service_count) }}</b> veri güncel değil</span>
        <button type="button" class="overview-incidents-link" @click="emit('inspectIncidents')"><b>{{ count(overview?.open_incidents) }}</b> açık olay · İncele →</button>
      </div>
      <button class="secondary-button" :disabled="loading" type="button" @click="emit('refresh')">Yenile</button>
    </div>

    <div v-if="loading && overview" class="refresh-indicator" role="status">Sistem özeti güncelleniyor</div>
    <LoadingSkeleton v-if="loading && !overview" variant="overview" />
    <p v-else-if="error" class="notice notice--error" role="alert">Sistem özeti alınamadı: {{ error }}.</p>
    <p v-else-if="overview && !overview.services.length" class="notice">Henüz sistem özetinde gösterilecek servis ölçümü bulunmuyor.</p>

    <template v-else-if="overview">
      <p class="overview-guidance">Sorun görülen veya ölçümü geciken servisleri açın. İlişkili uyarıların kanıtlarını Olaylar ekranında görebilirsiniz.</p>

      <div class="overflow-hidden rounded-[10px] border border-[#d4d9de] bg-white shadow-[0_5px_15px_rgba(20, 37, 58, .035)]">
        <div class="flex flex-wrap items-end justify-between gap-2 border-b border-[#dde1e5] px-5 py-4">
          <div>
            <h2 class="m-0 text-[17px] font-semibold text-ink">Mikroservisler</h2>
            <p class="mt-1 mb-0 text-[13px] leading-5 text-muted">Her satır ilgili metriğin en son tamamlanan gerçek ölçüm penceresini gösterir.</p>
          </div>
        </div>

        <div class="divide-y divide-[#dde1e5]">
          <article v-for="service in overview.services" :key="service.service" class="px-5 py-5 hover:bg-surface-alt">
            <div class="flex flex-wrap items-start justify-between gap-3">
              <div><strong class="block text-[16px] text-ink">{{ service.service }}</strong><p class="mt-1 mb-0 text-[13px] text-muted">{{ statusLabel(service.status) }} {{ windowLabel(service.last_window) }}</p></div>
              <button type="button" class="rounded-md border border-[#a0a9b3] bg-white px-3 py-2 text-[13px] font-bold text-[#293d56] hover:border-[#224571] hover:bg-surface-alt" @click="emit('inspectService', service.service)">Servisi aç</button>
            </div>

            <div class="service-glance" aria-label="Önemli ölçümler">
              <span>Yanıt süresi p95: <strong>{{ number(service.p95_latency_ms, ' ms') }}</strong></span>
              <span>Hata oranı: <strong>{{ number(service.error_rate_percent, '%', 1) }}</strong></span>
              <span>Anomali: <strong>{{ service.anomaly ? severityLabel(service.anomaly.severity) : 'Yok' }}</strong></span>
            </div>
            <details class="service-metrics-disclosure">
              <summary>Ayrıntılı ölçümleri göster</summary>
              <div class="grid gap-x-5 gap-y-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
              <section class="border-t border-line pt-2.5" aria-label="HTTP metrikleri">
                <h3 class="m-0 text-[10px] font-bold tracking-[.05em] text-muted">HTTP</h3>
                <dl class="mt-2 grid grid-cols-3 gap-3 text-[11px]"><div><dt class="text-muted">İstek</dt><dd class="mt-1 ml-0 font-bold text-ink">{{ number(service.request_count) }}</dd></div><div><dt class="text-muted">Hata</dt><dd class="mt-1 ml-0 font-bold text-ink">{{ number(service.error_rate_percent, '%', 1) }}</dd></div><div><dt class="text-muted">p95</dt><dd class="mt-1 ml-0 font-bold text-ink">{{ number(service.p95_latency_ms, ' ms') }}</dd></div></dl>
              </section>
              <section class="border-t border-line pt-2.5" aria-label="Runtime metrikleri">
                <h3 class="m-0 text-[12px] font-bold tracking-[.05em] text-muted">Çalışma ortamı</h3>
                <dl class="mt-2 grid grid-cols-2 gap-3 text-[11px]"><div><dt class="text-muted">CPU</dt><dd class="mt-1 ml-0 font-bold text-ink">{{ number(service.cpu_percent, '%', 1) }}</dd></div><div><dt class="text-muted">RAM</dt><dd class="mt-1 ml-0 font-bold text-ink">{{ number(service.memory_mb, ' MB', 1) }}</dd></div></dl>
              </section>
              <section class="border-t border-line pt-2.5" aria-label="Veritabanı metrikleri">
                <h3 class="m-0 text-[12px] font-bold tracking-[.05em] text-muted">Veritabanı</h3>
                <dl class="mt-2 grid grid-cols-2 gap-3 text-[11px]"><div><dt class="text-muted">Sorgu p95</dt><dd class="mt-1 ml-0 font-bold text-ink">{{ number(service.db_query_p95_ms, ' ms') }}</dd></div><div><dt class="text-muted">Bağlantı</dt><dd class="mt-1 ml-0 font-bold text-ink">{{ number(service.db_connections) }}</dd></div></dl>
              </section>
              <section class="border-t border-line pt-2.5" aria-label="Kuyruk metrikleri">
                <h3 class="m-0 text-[12px] font-bold tracking-[.05em] text-muted">Kuyruk</h3>
                <dl class="mt-2 grid grid-cols-3 gap-3 text-[11px]"><div><dt class="text-muted">Bekleyen</dt><dd class="mt-1 ml-0 font-bold text-ink">{{ number(service.queue_depth) }}</dd></div><div><dt class="text-muted">En eski</dt><dd class="mt-1 ml-0 font-bold text-ink">{{ number(service.queue_oldest_age_seconds, ' sn') }}</dd></div><div><dt class="text-muted">Hatalı</dt><dd class="mt-1 ml-0 font-bold text-ink">{{ number(service.failed_task_count) }}</dd></div></dl>
              </section>
              <section class="border-t border-line pt-2.5" aria-label="Analiz sonuçları">
                <h3 class="m-0 text-[12px] font-bold tracking-[.05em] text-muted">Olağan dışı davranış</h3>
                <p class="mt-2 mb-0 text-[12px] text-ink">{{ service.anomaly ? severityLabel(service.anomaly.severity) : 'Belirlenmedi' }}</p>
              </section>
              </div>
            </details>
          </article>
        </div>
      </div>

      <section v-if="dependencyServices.length" class="rounded-[10px] border border-line bg-surface-alt px-5 py-4" aria-labelledby="service-flow-title">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div><h2 id="service-flow-title" class="m-0 text-[14px] font-semibold text-ink">Servis akışı</h2><p class="mt-1 mb-0 text-[12px] leading-5 text-muted">Siparişten raporlamaya uzanan bağımlılık sırası</p></div>
          <div class="flex flex-wrap items-center gap-2 text-[11px] font-semibold text-[#344254]"><template v-for="(service, index) in dependencyServices" :key="service"><span class="rounded-md border border-[#d4d8dd] bg-white px-3 py-2">{{ service }}</span><span v-if="index < dependencyServices.length - 1" aria-hidden="true" class="text-muted">→</span></template></div>
        </div>
      </section>
    </template>
  </section>
</template>
