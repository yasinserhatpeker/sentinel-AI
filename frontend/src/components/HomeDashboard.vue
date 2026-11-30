<script setup lang="ts">
import type { SystemOverviewResponse } from "../telemetry/types";
import LoadingSkeleton from "./LoadingSkeleton.vue";

type WorkspaceView = "overview" | "service" | "incidents";

defineProps<{
  overview: SystemOverviewResponse | null;
  loading: boolean;
  error: string;
}>();

const emit = defineEmits<{ navigate: [view: WorkspaceView] }>();

const quickActions: Array<{ view: WorkspaceView; title: string; description: string }> = [
  { view: "overview", title: "Sistemin durumunu incele", description: "Tüm servislerin sağlık durumunu ve birbirlerini nasıl etkilediğini birlikte görün." },
  { view: "service", title: "Bir servisi analiz et", description: "İstek, gecikme, işlemci, Database ve Queue ölçümlerini ayrıntılı inceleyin." },
  { view: "incidents", title: "Olayları incele", description: "İlgili servisleri, zaman çizelgesini ve kararın dayandığı kanıtları görün." },
];

const workflow = [
  { title: "Ölçümler toplanır", description: "Gerçek HTTP istekleri, CPU, bellek, Database ve Queue davranışı kaydedilir." },
  { title: "Ölçümler incelenir", description: "Servislerin davranışındaki olağan dışı değişimler belirlenir." },
  { title: "İlgili sinyaller birleştirilir", description: "Yakın zamanlı ve ilişkili servislerdeki sinyaller tek olayda toplanır." },
  { title: "Olay incelenir", description: "Etkilenen servisler, kanıtlar ve olası nedenler birlikte görüntülenir." },
];

const frequentlyAskedQuestions = [
  { question: "Bir servisin sağlıklı olup olmadığını nereden görebilirim?", answer: "Sistem özeti tüm servislerin en güncel sağlık durumunu birlikte gösterir. Ayrıntı gerektiğinde Servis sağlığı ekranından HTTP, Runtime, Database ve Queue metriklerini seçili zaman aralığında inceleyebilirsiniz." },
  { question: "Veri güncel değil ne demek?", answer: "Son ölçüm veya sağlık kararı için gereken ölçüm 15 dakikadan eskidir. Servisin gerçekten sağlıklı olup olmadığını bu durumda söyleyemeyiz; servis ayrıntısında ölçümlerin zamanını kontrol edin." },
  { question: "Olağan dışı ölçüm kesin arıza demek mi?", answer: "Hayır. Bu, serviste dikkat edilmesi gereken bir değişimi gösterir. İlgili olayın kanıtlarını ve servis ölçümlerini birlikte inceleyin." },
  { question: "p50, p95 ve p99 gecikme değerleri arasındaki fark nedir?", answer: "p50 tipik istek süresini, p95 yavaş istek grubunu, p99 ise en kötü uç davranışı gösterir. Ortalama normal görünürken p95 veya p99 yükseliyorsa kullanıcıların bir bölümü ciddi yavaşlık yaşıyor olabilir." },
  { question: "Queue derinliği neden sürekli yükselir?", answer: "Queue derinliği, worker tarafından henüz tamamlanmamış arka plan işi sayısıdır. Üretim hızı tüketim hızını geçtiğinde, worker yavaşladığında veya hata aldığında yükselir. En eski mesajın yaşıyla birlikte incelenmelidir." },
  { question: "Bir olayın nedeni kesin olarak biliniyor mu?", answer: "Olası neden ve öneriler, mevcut ölçümler ile kayıtlardan oluşturulur. İnceleme sırasında kanıtlarla doğrulanmalıdır." },
];

const services = [
  ["orders-api", "Sipariş oluşturma ve servis bağımlılığı akışının başlangıç noktası."],
  ["payments-api", "Ödeme yetkilendirmesi ve arka plan ödeme işlerini yürütür."],
  ["inventory-api", "Stok kontrolü, rezervasyon ve Database ağırlıklı işlemleri yürütür."],
  ["notifications-api", "Bildirim kayıtlarını ve asenkron teslimat işlerini yönetir."],
  ["reporting-worker", "Rapor işlerini Queue üzerinden tüketir ve arka plan işleme davranışını üretir."],
];
</script>

<template>
  <div class="home-dashboard">
    <section class="home-hero">
      <div>
        <h2>SentinelAI nasıl kullanılır?</h2>
        <p>Önce genel duruma bakın. İncelenmesi gereken bir servis varsa ayrıntısını açın; ilişkili sinyalleri Olaylar ekranında birlikte değerlendirin.</p>
      </div>
      <button type="button" class="primary-button" @click="emit('navigate', 'overview')">Sistem özetine git</button>
    </section>

    <section aria-labelledby="system-now-title">
      <div class="section-heading">
        <div><h2 id="system-now-title">Servis durumu</h2></div>
        <span v-if="overview">yerel ortam</span>
      </div>
      <div v-if="loading && overview" class="refresh-indicator" role="status">Sistem özeti güncelleniyor</div>
      <LoadingSkeleton v-if="loading && !overview" variant="home" />
      <p v-else-if="error" class="notice notice--error" role="alert">Sistem özeti alınamadı: {{ error }}.</p>
      <div v-else class="home-status-grid">
        <article><span>Sağlıklı servisler</span><strong>{{ overview?.healthy_service_count ?? '—' }}</strong><small>Son tamamlanan ölçüm döneminde normal çalışan servisler</small></article>
        <article><span>İncelenecek servisler</span><strong>{{ overview?.degraded_service_count ?? '—' }}</strong><small>Güncel ölçümlerde sorun işareti görülen servisler</small></article>
        <article><span>Verisi güncel olmayanlar</span><strong>{{ overview?.unknown_service_count ?? '—' }}</strong><small>Son ölçümü 15 dakikadan eski servisler</small></article>
      </div>
    </section>

    <section class="home-section home-section--soft" aria-labelledby="actions-title">
      <div class="section-heading"><div><h2 id="actions-title">Üç adımda inceleme</h2></div></div>
      <div class="home-action-grid">
        <button v-for="action in quickActions" :key="action.view" type="button" @click="emit('navigate', action.view)">
          <strong>{{ action.title }}</strong><p>{{ action.description }}</p><small>İncele →</small>
        </button>
      </div>
    </section>

    <section class="home-section" aria-labelledby="workflow-title">
      <div class="section-heading"><div><h2 id="workflow-title">Sistem nasıl çalışır?</h2></div></div>
      <ol class="workflow-list">
        <li v-for="(step, index) in workflow" :key="step.title"><span>{{ index + 1 }}</span><div><strong>{{ step.title }}</strong><p>{{ step.description }}</p></div></li>
      </ol>
    </section>

    <section class="home-section home-section--split">
      <div>
        <div class="section-heading"><div><h2>Sıkça sorulan sorular</h2></div></div>
        <div class="faq-list">
          <details v-for="item in frequentlyAskedQuestions" :key="item.question"><summary>{{ item.question }}<span aria-hidden="true">+</span></summary><p>{{ item.answer }}</p></details>
        </div>
      </div>
      <aside class="service-guide">
        <h2>Servisler</h2>
        <dl><div v-for="service in services" :key="service[0]"><dt>{{ service[0] }}</dt><dd>{{ service[1] }}</dd></div></dl>
        <button type="button" class="secondary-button" @click="emit('navigate', 'service')">Servis sağlığı ekranını aç</button>
      </aside>
    </section>
  </div>
</template>
