<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";

import ConfirmDialog from "../components/dashboard/ConfirmDialog.vue";
import DriftShapes from "../components/dashboard/DriftShapes.vue";
import OwlMark from "../components/shared/OwlMark.vue";
import { useSessionStore } from "../stores/session";
import { useToastStore } from "../stores/toast";
import { useWorkspaceStore } from "../stores/workspace";
import { createConnectionCheck, type CheckState } from "../workspace/connection-check";
import { collectorSnippet, composeConfigSnippet, composeServiceSnippet, type ConnectionMode, DEFAULT_ENVIRONMENT, deploymentSnippet, directSnippet, keyLine, planLabels, UPGRADE_PATH, usageLabel } from "../workspace/plan";
import { createIngestionKey, getIngestionKeys, revokeIngestionKey } from "../workspace/service";
import type { IngestionKey } from "../workspace/types";

const session = useSessionStore();
const workspace = useWorkspaceStore();
const toasts = useToastStore();
const keys = ref<IngestionKey[]>([]);
const keysFailed = ref(false);
const label = ref("");
const creating = ref(false);
const issued = ref<{ prefix: string; token: string } | null>(null);
const copied = ref("");
const mode = ref<ConnectionMode>("direct");
const checkState = ref<CheckState>("idle");
const arrived = ref<string[]>([]);
const revoking = ref<IngestionKey | null>(null);

const current = computed(() => workspace.current);
const origin = window.location.origin;
const modes: { id: ConnectionMode; label: string; hint: string }[] = [
  { id: "direct", label: "Doğrudan", hint: "Servisiniz OpenTelemetry kütüphanesiyle ölçüm üretiyorsa ek program gerekmez. Bu satırları servisin ortam değişkenlerine ekleyip servisi yeniden başlatın. Servis adını kendi adınızla değiştirin." },
  { id: "compose", label: "Docker Compose", hint: "Projenize küçük bir aktarıcı servis ekler. Servisleriniz ölçümlerini ona, o da Sentinel'e gönderir. Servislerinizde OTEL_EXPORTER_OTLP_ENDPOINT=http://sentinel-collector:4318 olsun." },
  { id: "collector", label: "Mevcut Collector", hint: "Zaten bir OpenTelemetry Collector çalıştırıyorsanız bu parçaları ayarına ve mevcut pipeline'larınıza ekleyin." },
];
// The fresh secret lives only in this component; it is never stored or logged.
const secret = computed(() => issued.value?.token ?? null);
const blocks = computed<{ id: string; title: string; body: string }[]>(() => {
  if (mode.value === "direct") return [{ id: "direct", title: "Ortam değişkenleri", body: directSnippet(origin, secret.value) }];
  if (mode.value === "compose") {
    return [
      { id: "env", title: ".env", body: keyLine(secret.value, "dotenv") },
      { id: "compose", title: "docker-compose.yml", body: composeServiceSnippet() },
      { id: "compose-config", title: "sentinel-collector.yaml", body: composeConfigSnippet(origin) },
    ];
  }
  return [
    { id: "collector-env", title: "Collector ortamı", body: keyLine(secret.value) },
    { id: "collector", title: "Collector ayarı", body: collectorSnippet(origin) },
  ];
});
const modeHint = computed(() => modes.find((item) => item.id === mode.value)?.hint ?? "");
const checkText = computed(() => {
  if (checkState.value === "waiting") return "İlk ölçüm bekleniyor…";
  if (checkState.value === "connected") return `${arrived.value.join(", ")} bağlandı. Ölçümler birkaç dakika içinde panelde görünür.`;
  if (checkState.value === "expired") return "10 dakika içinde ölçüm gelmedi. Anahtarı ve adresi kontrol edip yeniden deneyin.";
  return "Ayarları uyguladıktan sonra kontrolü başlatın. Sayfa yeni servisleri kendiliğinden fark eder.";
});
const check = createConnectionCheck({
  refresh: () => workspace.refresh(),
  services: () => workspace.current?.services ?? [],
  onNew: (names) => {
    arrived.value = names;
    toasts.success(`${names.join(", ")} bağlandı.`);
  },
  onState: (state) => { checkState.value = state; },
});
function startCheck() { arrived.value = []; check.start(); }
const deploySnippet = computed(() => deploymentSnippet(window.location.origin));
const activeKeys = computed(() => keys.value.filter((key) => key.active));
const say = computed(() => {
  if (!current.value) return "";
  if (!current.value.service_count) return "Servislerinizi bağlayın. İlk ölçüm geldiği anda izlemeye başlarım.";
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
  try {
    const result = await session.withFreshAccess((token) => createIngestionKey(token, label.value.trim()));
    issued.value = { prefix: result.key.prefix, token: result.token };
    label.value = "";
    await loadKeys();
  } catch {
    toasts.error("Anahtar oluşturulamadı. Biraz sonra tekrar deneyin.");
  } finally {
    creating.value = false;
  }
}

async function revokeConfirmed() {
  const key = revoking.value;
  revoking.value = null;
  if (!key) return;
  try {
    await session.withFreshAccess((token) => revokeIngestionKey(token, key.id));
    if (issued.value?.prefix === key.prefix) issued.value = null;
    toasts.success(`${key.label || "Adsız anahtar"} iptal edildi.`);
    await loadKeys();
  } catch {
    toasts.error("Anahtar iptal edilemedi. Biraz sonra tekrar deneyin.");
  }
}

async function copy(kind: string, text: string) {
  try {
    await navigator.clipboard.writeText(text);
    copied.value = kind;
    // Copying a connection block is the moment the user goes to apply it.
    if (kind !== "token" && kind !== "deploy" && checkState.value !== "waiting") startCheck();
    window.setTimeout(() => { if (copied.value === kind) copied.value = ""; }, 2000);
  } catch {
    copied.value = "";
    toasts.error("Kopyalanamadı. Metni seçip elle kopyalayın.");
  }
}

onBeforeUnmount(() => check.stop());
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
      <p class="dash-note">Üç adımda bağlanırsınız ve uygulama kodunu değiştirmeniz gerekmez. Anahtar, ölçümlerin hangi projeye ait olduğunu belirler.</p>
    </div>
  </section>

  <section v-if="current" class="setup-card setup-steps dash-rise" style="--rise-delay: 120ms" aria-labelledby="steps-title">
    <div class="dash-section-head"><h2 id="steps-title">Bağlantı adımları</h2></div>
    <ol class="setup-flow">
      <li>
        <h3>Anahtar oluşturun</h3>
        <p class="setup-note">Anahtar bir kez gösterilir. Bu sayfada kaldığınız sürece 2. adımdaki satıra kendiliğinden yazılır.</p>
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
              <input id="key-label" v-model="label" maxlength="64" placeholder="Örneğin üretim servisleri" autocomplete="off" />
              <button type="submit" class="dash-btn" :disabled="creating">{{ creating ? "Oluşturuluyor" : "Anahtar oluştur" }}</button>
            </div>
          </form>
          <p v-else class="setup-empty">Anahtarları yalnızca proje sahibi oluşturabilir.</p>
      </li>
      <li>
        <h3>Servislerinizi bağlayın</h3>
        <div class="setup-modes" role="radiogroup" aria-label="Bağlantı yolu">
          <label v-for="item in modes" :key="item.id" class="setup-mode" :class="{ 'setup-mode--on': mode === item.id }">
            <input v-model="mode" type="radio" name="connection-mode" :value="item.id" />
            <span>{{ item.label }}</span>
          </label>
        </div>
        <p class="setup-note">{{ modeHint }}</p>
        <div v-for="block in blocks" :key="block.id" class="setup-block">
          <p class="setup-file">{{ block.title }}</p>
          <div class="setup-snippet">
            <pre><code>{{ block.body }}</code></pre>
            <button type="button" class="dash-btn dash-btn--quiet" @click="copy(block.id, block.body)">{{ copied === block.id ? "Kopyalandı" : "Kopyala" }}</button>
          </div>
        </div>
      </li>
      <li>
        <h3>Bağlantıyı kontrol edin</h3>
        <p class="setup-check" :data-state="checkState" role="status" aria-live="polite">
          <span v-if="checkState === 'waiting'" class="setup-pulse" aria-hidden="true"></span>
          <svg v-else-if="checkState === 'connected'" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 5 5 9-10" /></svg>
          {{ checkText }}
        </p>
        <div class="setup-check-actions">
          <button v-if="checkState === 'waiting'" type="button" class="dash-btn dash-btn--quiet" @click="check.stop()">Kontrolü durdur</button>
          <button v-else type="button" class="dash-btn" @click="startCheck">{{ checkState === "idle" ? "Bağlantıyı kontrol et" : "Yeniden kontrol et" }}</button>
          <RouterLink v-if="checkState === 'connected'" class="dash-link" to="/genel-durum">Genel duruma git <span class="dash-arrow" aria-hidden="true">→</span></RouterLink>
        </div>
      </li>
    </ol>

    <details class="setup-advanced">
      <summary>Gelişmiş</summary>
      <div class="setup-advanced-body">
        <h3 class="setup-subhead">Ortam adı</h3>
        <p class="setup-note">Ayarlar ölçümleri <code>{{ DEFAULT_ENVIRONMENT }}</code> ortamı olarak gönderir. Test ortamınızı ayrı görmek için <code>deployment.environment.name</code> değerini örneğin <code>staging</code> yapın. Küçük harf, rakam ve tire kullanın.</p>
        <h3 class="setup-subhead">Sürüm yayınlarını bildirin</h3>
        <p class="setup-note">Yayın adımınızın sonuna bu isteği ekleyin. Bir olay başlamadan kısa süre önce yeni sürüm çıktıysa olay sayfasında görürsünüz. Servis ve sürüm adını kendi değerlerinizle değiştirin.</p>
        <div class="setup-snippet">
          <pre><code>{{ deploySnippet }}</code></pre>
          <button type="button" class="dash-btn dash-btn--quiet" @click="copy('deploy', deploySnippet)">{{ copied === "deploy" ? "Kopyalandı" : "Kopyala" }}</button>
        </div>
      </div>
    </details>
  </section>

  <div v-if="current" class="setup-grid">
    <section class="setup-card dash-rise" style="--rise-delay: 140ms" aria-labelledby="plan-title">
      <div class="dash-section-head">
        <h2 id="plan-title">Plan</h2>
        <span class="setup-plan" :data-plan="current.plan">{{ planLabels[current.plan] }}</span>
      </div>
      <p class="setup-usage"><strong>{{ usageLabel(current) }}</strong> izleniyor</p>
      <p class="setup-note">Servis sayısında sınır yok. Planlar yalnızca proje sayısında ayrılır.</p>
      <ul v-if="current.services.length" class="setup-services">
        <li v-for="item in current.services" :key="`${item.environment}/${item.service}`">
          <strong>{{ item.service }}</strong>
        </li>
      </ul>
      <p v-else class="setup-empty">Henüz ölçüm gelmedi. İlk servisiniz bağlandığında burada görünür.</p>
      <RouterLink v-if="current.plan === 'free' && !workspace.isSuperuser" class="dash-link" :to="UPGRADE_PATH">Daha fazla proje için Premium'a yükseltin <span class="dash-arrow" aria-hidden="true">→</span></RouterLink>
    </section>

    <section class="setup-card dash-rise" style="--rise-delay: 200ms" aria-labelledby="keys-title">
      <div class="dash-section-head"><h2 id="keys-title">Anahtarlar</h2><span class="setup-count">{{ activeKeys.length }} etkin</span></div>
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
      <p v-else class="setup-empty">Henüz anahtar yok.</p>
    </section>
  </div>


  <p v-if="!current && workspace.failed" class="setup-error" role="alert">Proje bilgisi yüklenemedi. Sayfayı yenileyin.</p>

  <ConfirmDialog :open="Boolean(revoking)" title="Anahtar iptal edilsin mi?" confirm-label="Evet, iptal et" @confirm="revokeConfirmed" @cancel="revoking = null">
    Bu anahtarı kullanan servisler ölçüm gönderemez. Bu işlem geri alınamaz.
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
.setup-token { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.setup-token code { flex: 1; min-width: 0; overflow-wrap: anywhere; word-break: break-all; padding: 10px 12px; border-radius: 8px; background: var(--color-card); color: var(--color-heading); font-size: 13px; }
.setup-dismiss { justify-self: start; padding: 0; border: 0; background: none; cursor: pointer; }
.setup-empty { margin: 0; color: var(--color-muted); font-size: 14px; line-height: 1.5; }
.setup-error { margin: 0; color: var(--color-danger); font-size: 14px; }
.setup-flow { display: grid; grid-template-columns: minmax(0, 1fr); gap: 0; min-width: 0; margin: 0; padding: 0; counter-reset: step; list-style: none; }
.setup-flow > li > * { min-width: 0; }
.setup-flow .setup-note { overflow-wrap: anywhere; }
.setup-flow > li { display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; align-content: start; position: relative; min-width: 0; padding: 0 0 26px 48px; counter-increment: step; font-size: 14px; line-height: 1.5; color: var(--color-ink); }
.setup-flow > li::before { content: counter(step); position: absolute; top: 0; left: 0; display: grid; width: 30px; height: 30px; place-items: center; border: 2px solid var(--color-primary); border-radius: 50%; background: var(--color-card); color: var(--color-heading); font-weight: 700; }
.setup-flow > li:not(:last-child)::after { content: ""; position: absolute; top: 34px; bottom: 4px; left: 14px; width: 2px; background: var(--color-line); }
.setup-flow h3 { margin: 4px 0 0; color: var(--color-heading); font-size: 16px; font-weight: 650; }
.setup-steps strong { color: var(--color-heading); font-weight: 650; }
.setup-modes { display: inline-flex; flex-wrap: wrap; gap: 4px; justify-self: start; padding: 4px; border: 1px solid var(--color-line); border-radius: 12px; background: var(--color-surface-alt); }
.setup-mode { position: relative; display: inline-flex; min-height: 38px; align-items: center; padding: 0 14px; border-radius: 9px; color: var(--color-muted); font-size: 14px; font-weight: 650; cursor: pointer; }
.setup-mode input { position: absolute; inset: 0; opacity: 0; cursor: pointer; }
.setup-mode--on { background: var(--color-card); color: var(--color-heading); box-shadow: 0 1px 3px rgba(22, 36, 53, .12); }
.setup-mode:has(input:focus-visible) { outline: 3px solid var(--color-focus); outline-offset: 2px; }
.setup-block { display: grid; gap: 6px; min-width: 0; }
.setup-file { margin: 0; color: var(--color-muted); font-family: var(--font-mono, ui-monospace, monospace); font-size: 12.5px; font-weight: 600; }
.setup-check { display: flex; align-items: center; gap: 10px; margin: 0; padding: 12px 14px; border-radius: 10px; background: var(--color-surface-alt); color: var(--color-ink); }
.setup-check[data-state="connected"] { background: var(--color-toast-success-bg); color: var(--color-toast-success-ink); }
.setup-check svg { flex: none; }
.setup-pulse { flex: none; width: 10px; height: 10px; border-radius: 50%; background: var(--color-primary); animation: setup-pulse 1.4s ease-in-out infinite; }
@keyframes setup-pulse { 0%, 100% { opacity: .35; transform: scale(.85); } 50% { opacity: 1; transform: scale(1.1); } }
@media (prefers-reduced-motion: reduce) { .setup-pulse { animation: none; } }
.setup-check-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 14px; }
.setup-advanced { min-width: 0; padding-top: 14px; border-top: 1px solid var(--color-line); }
.setup-advanced .setup-note { overflow-wrap: anywhere; }
.setup-advanced summary { color: var(--color-heading); font-size: 15px; font-weight: 650; cursor: pointer; }
.setup-advanced-body { display: grid; grid-template-columns: minmax(0, 1fr); gap: 10px; min-width: 0; margin-top: 12px; }
.setup-steps code, .setup-keys code { font-size: 12.5px; }
/* Long commands scroll inside the block instead of widening the page. */
.setup-steps { min-width: 0; }
.setup-snippet { position: relative; min-width: 0; max-width: 100%; }
.setup-subhead { margin: 8px 0 0; color: var(--color-heading); font-size: 16px; font-weight: 650; }
.setup-note { margin: 0; font-size: 14px; line-height: 1.6; }
.setup-snippet pre { margin: 0; overflow: hidden; white-space: pre-wrap; overflow-wrap: anywhere; padding: 18px 120px 18px 20px; border-radius: 12px; background: var(--color-scene); color: var(--color-band-ink); font-size: 13px; line-height: 1.6; }
.setup-snippet .dash-btn { position: absolute; top: 10px; right: 10px; }
@media (max-width: 900px) {
  .setup-grid { grid-template-columns: 1fr; }
  .setup-flow > li { padding-left: 40px; }
  .setup-snippet pre { padding: 58px 16px 16px; }
}
</style>
