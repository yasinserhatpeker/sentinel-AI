<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import ConfirmDialog from "../components/dashboard/ConfirmDialog.vue";
import DriftShapes from "../components/dashboard/DriftShapes.vue";
import OwlMark from "../components/shared/OwlMark.vue";
import { useSessionStore } from "../stores/session";
import { useWorkspaceStore } from "../stores/workspace";
import { atLimit, collectorSnippet, deploymentSnippet, planLabels, usageLabel, usageShare } from "../workspace/plan";
import { createIngestionKey, getIngestionKeys, revokeIngestionKey } from "../workspace/service";
import type { IngestionKey } from "../workspace/types";

const session = useSessionStore();
const workspace = useWorkspaceStore();
const keys = ref<IngestionKey[]>([]);
const keysFailed = ref(false);
const label = ref("");
const creating = ref(false);
const issued = ref<{ prefix: string; token: string } | null>(null);
const copied = ref<"" | "token" | "snippet" | "deploy">("");
const revoking = ref<IngestionKey | null>(null);
const actionError = ref("");

const current = computed(() => workspace.current);
const share = computed(() => (current.value ? usageShare(current.value) : null));
const full = computed(() => (current.value ? atLimit(current.value) : false));
const snippet = computed(() => collectorSnippet(window.location.origin));
const deploySnippet = computed(() => deploymentSnippet(window.location.origin));
const activeKeys = computed(() => keys.value.filter((key) => key.active));
const say = computed(() => {
  if (!current.value) return "";
  if (!current.value.service_count) return "Servislerinizi bağlayın. İlk ölçüm geldiği anda izlemeye başlarım.";
  if (full.value) return "Planınızdaki bütün servisleri izliyorum. Yeni bir servis eklemek için planınızı büyütün.";
  return `${current.value.service_count} servisinizi izliyorum.`;
});

function dateLabel(value: string | null): string {
  if (!value) return "Henüz kullanılmadı";
  return new Date(value).toLocaleString("tr-TR", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
}

async function loadKeys() {
  try {
    keys.value = (await session.withFreshAccess((token) => getIngestionKeys(token))).results;
    keysFailed.value = false;
  } catch {
    keysFailed.value = true;
  }
}

async function createKey() {
  creating.value = true;
  actionError.value = "";
  try {
    const result = await session.withFreshAccess((token) => createIngestionKey(token, label.value.trim()));
    issued.value = { prefix: result.key.prefix, token: result.token };
    label.value = "";
    await loadKeys();
  } catch {
    actionError.value = "Anahtar oluşturulamadı. Biraz sonra tekrar deneyin.";
  } finally {
    creating.value = false;
  }
}

async function revokeConfirmed() {
  const key = revoking.value;
  revoking.value = null;
  if (!key) return;
  actionError.value = "";
  try {
    await session.withFreshAccess((token) => revokeIngestionKey(token, key.id));
    if (issued.value?.prefix === key.prefix) issued.value = null;
    await loadKeys();
  } catch {
    actionError.value = "Anahtar iptal edilemedi. Biraz sonra tekrar deneyin.";
  }
}

async function copy(kind: "token" | "snippet" | "deploy", text: string) {
  try {
    await navigator.clipboard.writeText(text);
    copied.value = kind;
    window.setTimeout(() => { if (copied.value === kind) copied.value = ""; }, 2000);
  } catch {
    copied.value = "";
  }
}

onMounted(() => {
  void workspace.refresh();
  void loadKeys();
});
</script>

<template>
  <section v-if="current" class="setup-intro dash-scene dash-rise" style="--rise-delay: 60ms" aria-labelledby="setup-title">
    <DriftShapes tone="light" />
    <OwlMark :size="88" />
    <div class="setup-intro-text">
      <p class="setup-eyebrow">{{ current.name }}</p>
      <h2 id="setup-title" class="dash-say">{{ say }}</h2>
      <p class="dash-note">Servisleriniz ölçümlerini OpenTelemetry Collector üzerinden gönderir. Anahtar ölçümlerin hangi projeye ait olduğunu belirler.</p>
    </div>
  </section>

  <div v-if="current" class="setup-grid">
    <section class="setup-card dash-rise" style="--rise-delay: 140ms" aria-labelledby="plan-title">
      <div class="dash-section-head">
        <h2 id="plan-title">Plan</h2>
        <span class="setup-plan" :data-plan="current.plan">{{ planLabels[current.plan] }}</span>
      </div>
      <p class="setup-usage"><strong>{{ usageLabel(current) }}</strong><span v-if="current.service_limit !== null"> kullanılıyor</span></p>
      <div v-if="share !== null" class="setup-meter" role="meter" :aria-valuenow="current.service_count" aria-valuemin="0" :aria-valuemax="current.service_limit ?? undefined" :aria-label="usageLabel(current)">
        <span :style="{ width: `${Math.round(share * 100)}%` }" :class="{ 'setup-meter--full': full }"></span>
      </div>
      <p v-if="full" class="setup-limit" role="status">Plan sınırına ulaştınız. Yeni servislerin ölçümleri kabul edilmiyor, mevcut servisleriniz izlenmeye devam ediyor.</p>
      <ul v-if="current.services.length" class="setup-services">
        <li v-for="item in current.services" :key="`${item.environment}/${item.service}`">
          <strong>{{ item.service }}</strong><span>{{ item.environment }}</span>
        </li>
      </ul>
      <p v-else class="setup-empty">Henüz ölçüm gelmedi. İlk servisiniz bağlandığında burada görünür.</p>
      <RouterLink v-if="current.plan === 'free'" class="dash-link" to="/contact">Daha fazla servis için Premium'a geçin <span class="dash-arrow" aria-hidden="true">→</span></RouterLink>
    </section>

    <section class="setup-card dash-rise" style="--rise-delay: 200ms" aria-labelledby="keys-title">
      <div class="dash-section-head"><h2 id="keys-title">Anahtarlar</h2><span class="setup-count">{{ activeKeys.length }} etkin</span></div>
      <div v-if="issued" class="setup-issued" role="status">
        <p><strong>Yeni anahtarınız hazır.</strong> Şimdi kopyalayın, bu anahtar bir daha gösterilmez.</p>
        <div class="setup-token">
          <code>{{ issued.token }}</code>
          <button type="button" class="dash-btn dash-btn--quiet" @click="copy('token', issued.token)">{{ copied === "token" ? "Kopyalandı" : "Kopyala" }}</button>
        </div>
        <button type="button" class="dash-link setup-dismiss" @click="issued = null">Kopyaladım, gizle</button>
      </div>
      <form v-if="workspace.canManageKeys" class="setup-create" @submit.prevent="createKey">
        <label for="key-label">Anahtar adı</label>
        <div>
          <input id="key-label" v-model="label" maxlength="64" placeholder="Örneğin üretim collector" autocomplete="off" />
          <button type="submit" class="dash-btn" :disabled="creating">{{ creating ? "Oluşturuluyor" : "Anahtar oluştur" }}</button>
        </div>
      </form>
      <p v-else class="setup-empty">Anahtarları yalnızca proje sahibi oluşturabilir.</p>
      <p v-if="actionError" class="setup-error" role="alert">{{ actionError }}</p>
      <p v-if="keysFailed" class="setup-error" role="alert">Anahtarlar yüklenemedi.</p>
      <ul v-else-if="keys.length" class="setup-keys">
        <li v-for="key in keys" :key="key.id" :class="{ 'setup-key--revoked': !key.active }">
          <div>
            <strong>{{ key.label || "Adsız anahtar" }}</strong>
            <span><code>snt_{{ key.prefix }}_…</code> · {{ key.active ? `Son kullanım: ${dateLabel(key.last_used_at)}` : "İptal edildi" }}</span>
          </div>
          <button v-if="key.active && workspace.canManageKeys" type="button" class="dash-btn dash-btn--quiet" @click="revoking = key">İptal et</button>
        </li>
      </ul>
      <p v-else-if="!issued" class="setup-empty">Henüz anahtar yok.</p>
    </section>
  </div>

  <section v-if="current" class="setup-card setup-steps dash-rise" style="--rise-delay: 260ms" aria-labelledby="steps-title">
    <div class="dash-section-head"><h2 id="steps-title">Bağlantı adımları</h2></div>
    <ol>
      <li><strong>Anahtar oluşturun</strong><span>Yukarıdan bir anahtar oluşturup kopyalayın. Collector çalışan makinede <code>SENTINEL_INGEST_KEY</code> ortam değişkenine yazın.</span></li>
      <li><strong>Collector ayarına ekleyin</strong><span>Aşağıdaki exporter'ı mevcut pipeline'larınıza ekleyin.</span></li>
      <li><strong>Ortam adını verin</strong><span>Servislerinizde <code>deployment.environment.name</code> özniteliğini ayarlayın, örneğin <code>production</code> ya da <code>staging</code>.</span></li>
    </ol>
    <div class="setup-snippet">
      <pre><code>{{ snippet }}</code></pre>
      <button type="button" class="dash-btn dash-btn--quiet" @click="copy('snippet', snippet)">{{ copied === "snippet" ? "Kopyalandı" : "Kopyala" }}</button>
    </div>
    <h3 class="setup-subhead">Sürüm yayınlarını bildirin</h3>
    <p class="setup-note">Yayın adımınızın sonuna bu isteği ekleyin. Bir olay başlamadan kısa süre önce yeni sürüm çıktıysa olay sayfasında görürsünüz. Servis ve sürüm adını kendi değerlerinizle değiştirin.</p>
    <div class="setup-snippet">
      <pre><code>{{ deploySnippet }}</code></pre>
      <button type="button" class="dash-btn dash-btn--quiet" @click="copy('deploy', deploySnippet)">{{ copied === "deploy" ? "Kopyalandı" : "Kopyala" }}</button>
    </div>
  </section>

  <p v-if="!current && workspace.failed" class="setup-error" role="alert">Proje bilgisi yüklenemedi. Sayfayı yenileyin.</p>

  <ConfirmDialog :open="Boolean(revoking)" title="Anahtar iptal edilsin mi?" confirm-label="Evet, iptal et" @confirm="revokeConfirmed" @cancel="revoking = null">
    Bu anahtarı kullanan collector ölçüm gönderemez. Bu işlem geri alınamaz.
  </ConfirmDialog>
</template>

<style scoped>
.setup-intro { display: flex; flex-wrap: wrap; align-items: center; gap: 24px; padding: 26px 30px; border: 1px solid var(--color-line); border-radius: 18px; background: var(--color-card); }
.setup-intro-text { display: flex; flex: 1 1 380px; flex-direction: column; gap: 10px; min-width: 0; }
.setup-eyebrow { margin: 0; color: var(--color-accent); font-size: 13px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; }
.setup-grid { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr); gap: 20px; align-items: start; }
.setup-card { display: flex; flex-direction: column; gap: 16px; padding: 22px 24px; border: 1px solid var(--color-line); border-radius: 16px; background: var(--color-card); }
.setup-plan { padding: 4px 12px; border-radius: 999px; background: var(--color-surface-alt); color: var(--color-heading); font-size: 13px; font-weight: 700; }
.setup-plan[data-plan="premium"], .setup-plan[data-plan="enterprise"] { background: var(--color-primary); color: var(--color-on-primary); }
.setup-usage { margin: 0; color: var(--color-muted); font-size: 15px; }
.setup-usage strong { color: var(--color-heading); font-family: var(--font-serif); font-size: 24px; font-weight: 500; letter-spacing: -.02em; }
.setup-meter { height: 10px; overflow: hidden; border-radius: 999px; background: var(--color-surface-alt); }
.setup-meter span { display: block; height: 100%; border-radius: inherit; background: var(--color-primary); transition: width 500ms cubic-bezier(.2, .7, .2, 1); }
.setup-meter .setup-meter--full { background: var(--color-accent); }
.setup-limit { margin: 0; padding: 12px 14px; border-radius: 10px; background: var(--color-surface-alt); color: var(--color-ink); font-size: 14px; line-height: 1.5; }
.setup-services, .setup-keys { display: grid; gap: 0; margin: 0; padding: 0; border-top: 1px solid var(--color-line); list-style: none; }
.setup-services li { display: flex; justify-content: space-between; gap: 12px; padding: 10px 2px; border-bottom: 1px solid var(--color-line); font-size: 14px; }
.setup-services strong { color: var(--color-heading); font-weight: 650; }
.setup-services span { color: var(--color-muted); }
.setup-keys li { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 12px 2px; border-bottom: 1px solid var(--color-line); }
.setup-keys li > div { display: grid; gap: 3px; min-width: 0; }
.setup-keys strong { color: var(--color-heading); font-size: 14px; font-weight: 650; }
.setup-keys span { color: var(--color-muted); font-size: 13px; }
.setup-key--revoked strong, .setup-key--revoked span { opacity: .6; }
.setup-keys .dash-btn, .setup-token .dash-btn, .setup-snippet .dash-btn { min-height: 38px; padding: 0 14px; flex: none; }
.setup-count { color: var(--color-muted); font-size: 13px; }
.setup-create { display: grid; gap: 8px; }
.setup-create label { color: var(--color-heading); font-size: 14px; font-weight: 650; }
.setup-create > div { display: flex; flex-wrap: wrap; gap: 10px; }
.setup-create input { flex: 1 1 200px; min-height: 46px; min-width: 0; padding: 0 12px; border: 1px solid var(--color-control-line); border-radius: 10px; background: var(--color-control); color: var(--color-ink); font: inherit; font-size: 14px; }
.setup-create input:focus { border-color: var(--color-primary); outline: 3px solid color-mix(in srgb, var(--color-primary) 25%, transparent); }
.setup-issued { display: grid; gap: 10px; padding: 14px; border: 1px solid var(--color-primary); border-radius: 12px; background: var(--color-surface-alt); }
.setup-issued p { margin: 0; color: var(--color-ink); font-size: 14px; line-height: 1.5; }
.setup-token { display: flex; align-items: center; gap: 10px; }
.setup-token code { flex: 1; min-width: 0; overflow-x: auto; padding: 10px 12px; border-radius: 8px; background: var(--color-card); color: var(--color-heading); font-size: 13px; white-space: nowrap; }
.setup-dismiss { justify-self: start; padding: 0; border: 0; background: none; cursor: pointer; }
.setup-empty { margin: 0; color: var(--color-muted); font-size: 14px; line-height: 1.5; }
.setup-error { margin: 0; color: var(--color-danger); font-size: 14px; }
.setup-steps ol { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 18px; margin: 0; padding: 0; counter-reset: step; list-style: none; }
.setup-steps li { display: grid; gap: 6px; align-content: start; padding-top: 40px; position: relative; counter-increment: step; font-size: 14px; line-height: 1.5; color: var(--color-ink); }
.setup-steps li::before { content: counter(step); position: absolute; top: 0; left: 0; display: grid; width: 30px; height: 30px; place-items: center; border: 2px solid var(--color-primary); border-radius: 50%; color: var(--color-heading); font-weight: 700; }
.setup-steps strong { color: var(--color-heading); font-weight: 650; }
.setup-steps code, .setup-keys code { font-size: 12.5px; }
/* Long commands scroll inside the block instead of widening the page. */
.setup-steps { min-width: 0; }
.setup-snippet { position: relative; min-width: 0; max-width: 100%; }
.setup-subhead { margin: 8px 0 0; color: var(--color-heading); font-size: 16px; font-weight: 650; }
.setup-note { margin: 0; font-size: 14px; line-height: 1.6; }
.setup-snippet pre { margin: 0; overflow-x: auto; padding: 18px 20px; border-radius: 12px; background: var(--color-scene); color: var(--color-band-ink); font-size: 13px; line-height: 1.6; }
.setup-snippet .dash-btn { position: absolute; top: 10px; right: 10px; }
@media (max-width: 900px) {
  .setup-grid, .setup-steps ol { grid-template-columns: 1fr; }
}
</style>
