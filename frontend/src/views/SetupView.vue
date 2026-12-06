<script setup lang="ts">
import { defineCopy, intlLocale, locale } from "../i18n";

// "words", not "copy" or "text": this page already uses both names for clipboard copying.
const words = defineCopy({
  tr: {
    modes: [
      { id: "direct" as ConnectionMode, label: "Doğrudan", hint: "Servisiniz OpenTelemetry kütüphanesiyle ölçüm üretiyorsa ek program gerekmez. Bu satırları servisin ortam değişkenlerine ekleyip servisi yeniden başlatın. Servis adını kendi adınızla değiştirin." },
      { id: "compose" as ConnectionMode, label: "Docker Compose", hint: "Projenize küçük bir aktarıcı servis ekler. Servisleriniz ölçümlerini ona, o da Sentinel'e gönderir. Servislerinizde OTEL_EXPORTER_OTLP_ENDPOINT=http://sentinel-collector:4318 olsun." },
      { id: "collector" as ConnectionMode, label: "Mevcut Collector", hint: "Zaten bir OpenTelemetry Collector çalıştırıyorsanız bu parçaları ayarına ve mevcut pipeline'larınıza ekleyin." },
    ],
    envVars: "Ortam değişkenleri", collectorEnv: "Collector ortamı", collectorConfig: "Collector ayarı",
    waiting: "İlk ölçüm bekleniyor…",
    connected: (names: string[]) => `${names.join(", ")} bağlandı. Ölçümler birkaç dakika içinde panelde görünür.`,
    expired: "10 dakika içinde ölçüm gelmedi. Anahtarı ve adresi kontrol edip yeniden deneyin.",
    idle: "Ayarları uyguladıktan sonra kontrolü başlatın. Sayfa yeni servisleri kendiliğinden fark eder.",
    connectedToast: (names: string[]) => `${names.join(", ")} bağlandı.`,
    sayEmpty: "Servislerinizi bağlayın. İlk ölçüm geldiği anda izlemeye başlarım.",
    sayWatching: (count: number) => `${count} servisinizi izliyorum.`,
    unused: "Henüz kullanılmadı",
    createFailed: "Anahtar oluşturulamadı. Biraz sonra tekrar deneyin.",
    revoked: (name: string) => `${name} iptal edildi.`, unnamed: "Adsız anahtar",
    revokeFailed: "Anahtar iptal edilemedi. Biraz sonra tekrar deneyin.",
    copyFailed: "Kopyalanamadı. Metni seçip elle kopyalayın.",
    intro: "Üç adımda bağlanırsınız ve uygulama kodunu değiştirmeniz gerekmez. Anahtar, ölçümlerin hangi projeye ait olduğunu belirler.",
    stepsTitle: "Bağlantı adımları", step1: "Anahtar oluşturun",
    step1Note: "Anahtar bir kez gösterilir. Bu sayfada kaldığınız sürece 2. adımdaki satıra kendiliğinden yazılır.",
    ready: "Yeni anahtarınız hazır.", readyNote: "Şimdi kopyalayın, bu anahtar bir daha gösterilmez.",
    copied: "Kopyalandı", copy: "Kopyala", hide: "Kopyaladım, gizle",
    keyName: "Anahtar adı", keyPlaceholder: "Örneğin üretim servisleri", creating: "Oluşturuluyor", create: "Anahtar oluştur",
    ownerOnly: "Anahtarları yalnızca proje sahibi oluşturabilir.",
    step2: "Servislerinizi bağlayın", modeLabel: "Bağlantı yolu", step3: "Bağlantıyı kontrol edin",
    stopCheck: "Kontrolü durdur", check: "Bağlantıyı kontrol et", recheck: "Yeniden kontrol et", toOverview: "Genel duruma git",
    advanced: "Gelişmiş", envTitle: "Ortam adı", releasesTitle: "Sürüm yayınlarını bildirin",
    releasesNote: "Yayın adımınızın sonuna bu isteği ekleyin. Bir olay başlamadan kısa süre önce yeni sürüm çıktıysa olay sayfasında görürsünüz. Servis ve sürüm adını kendi değerlerinizle değiştirin.",
    watching: (usage: string) => `${usage} izleniyor`,
    noLimit: "Servis sayısında sınır yok. Planlar yalnızca proje sayısında ayrılır.",
    noServices: "Henüz ölçüm gelmedi. İlk servisiniz bağlandığında burada görünür.",
    upgrade: "Daha fazla proje için Premium'a yükseltin",
    keys: "Anahtarlar", active: (count: number) => `${count} etkin`, keysFailed: "Anahtarlar yüklenemedi.",
    lastUsed: (when: string) => `Son kullanım: ${when}`, revokedLabel: "İptal edildi", revoke: "İptal et", noKeys: "Henüz anahtar yok.",
    projectFailed: "Proje bilgisi yüklenemedi. Sayfayı yenileyin.",
    revokeTitle: "Anahtar iptal edilsin mi?", revokeConfirm: "Evet, iptal et",
    revokeBody: "Bu anahtarı kullanan servisler ölçüm gönderemez. Bu işlem geri alınamaz.",
  },
  en: {
    modes: [
      { id: "direct" as ConnectionMode, label: "Direct", hint: "If your service already produces measurements with an OpenTelemetry library, you don't need anything else. Add these lines to the service's environment variables and restart it. Replace the service name with your own." },
      { id: "compose" as ConnectionMode, label: "Docker Compose", hint: "Adds a small forwarding service to your project. Your services send measurements to it, and it sends them on to Sentinel. Set OTEL_EXPORTER_OTLP_ENDPOINT=http://sentinel-collector:4318 on your services." },
      { id: "collector" as ConnectionMode, label: "Existing Collector", hint: "If you already run an OpenTelemetry Collector, add these parts to its config and to your existing pipelines." },
    ],
    envVars: "Environment variables", collectorEnv: "Collector environment", collectorConfig: "Collector config",
    waiting: "Waiting for the first measurement…",
    connected: (names: string[]) => `${names.join(", ")} connected. Measurements show up on the dashboard within a few minutes.`,
    expired: "No measurements arrived within 10 minutes. Check the key and the address, then try again.",
    idle: "Start the check after you apply the settings. The page notices new services on its own.",
    connectedToast: (names: string[]) => `${names.join(", ")} connected.`,
    sayEmpty: "Connect your services. I'll start watching as soon as the first measurement arrives.",
    sayWatching: (count: number) => (count === 1 ? "I'm watching your service." : `I'm watching your ${count} services.`),
    unused: "Not used yet",
    createFailed: "Couldn't create the key. Try again in a moment.",
    revoked: (name: string) => `${name} revoked.`, unnamed: "Unnamed key",
    revokeFailed: "Couldn't revoke the key. Try again in a moment.",
    copyFailed: "Couldn't copy. Select the text and copy it by hand.",
    intro: "You connect in three steps, with no changes to your application code. The key tells Sentinel which project the measurements belong to.",
    stepsTitle: "Connection steps", step1: "Create a key",
    step1Note: "The key is shown once. While you stay on this page, it's filled into the line in step 2 for you.",
    ready: "Your new key is ready.", readyNote: "Copy it now, it won't be shown again.",
    copied: "Copied", copy: "Copy", hide: "I've copied it, hide",
    keyName: "Key name", keyPlaceholder: "For example, production services", creating: "Creating", create: "Create key",
    ownerOnly: "Only the project owner can create keys.",
    step2: "Connect your services", modeLabel: "Connection method", step3: "Check the connection",
    stopCheck: "Stop checking", check: "Check connection", recheck: "Check again", toOverview: "Go to overview",
    advanced: "Advanced", envTitle: "Environment name", releasesTitle: "Report releases",
    releasesNote: "Add this request to the end of your release step. If a new version went out shortly before an incident, you'll see it on the incident page. Replace the service and version with your own values.",
    watching: (usage: string) => `Watching ${usage}`,
    noLimit: "There's no limit on services. Plans differ only by the number of projects.",
    noServices: "No measurements yet. Your first service shows up here once it's connected.",
    upgrade: "Upgrade to Premium for more projects",
    keys: "Keys", active: (count: number) => `${count} active`, keysFailed: "Couldn't load the keys.",
    lastUsed: (when: string) => `Last used: ${when}`, revokedLabel: "Revoked", revoke: "Revoke", noKeys: "No keys yet.",
    projectFailed: "Couldn't load the project. Refresh the page.",
    revokeTitle: "Revoke this key", revokeConfirm: "Yes, revoke it",
    revokeBody: "Services using this key won't be able to send measurements. This can't be undone.",
  },
});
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
const modes = computed<{ id: ConnectionMode; label: string; hint: string }[]>(() => words().modes);
// The fresh secret lives only in this component; it is never stored or logged.
const secret = computed(() => issued.value?.token ?? null);
const blocks = computed<{ id: string; title: string; body: string }[]>(() => {
  if (mode.value === "direct") return [{ id: "direct", title: words().envVars, body: directSnippet(origin, secret.value) }];
  if (mode.value === "compose") {
    return [
      { id: "env", title: ".env", body: keyLine(secret.value, "dotenv") },
      { id: "compose", title: "docker-compose.yml", body: composeServiceSnippet() },
      { id: "compose-config", title: "sentinel-collector.yaml", body: composeConfigSnippet(origin) },
    ];
  }
  return [
    { id: "collector-env", title: words().collectorEnv, body: keyLine(secret.value) },
    { id: "collector", title: words().collectorConfig, body: collectorSnippet(origin) },
  ];
});
const modeHint = computed(() => modes.value.find((item) => item.id === mode.value)?.hint ?? "");
const checkText = computed(() => {
  if (checkState.value === "waiting") return words().waiting;
  if (checkState.value === "connected") return words().connected(arrived.value);
  if (checkState.value === "expired") return words().expired;
  return words().idle;
});
const check = createConnectionCheck({
  refresh: () => workspace.refresh(),
  services: () => workspace.current?.services ?? [],
  onNew: (names) => {
    arrived.value = names;
    toasts.success(words().connectedToast(names));
  },
  onState: (state) => { checkState.value = state; },
});
function startCheck() { arrived.value = []; check.start(); }
const deploySnippet = computed(() => deploymentSnippet(window.location.origin));
const activeKeys = computed(() => keys.value.filter((key) => key.active));
const say = computed(() => {
  if (!current.value) return "";
  if (!current.value.service_count) return words().sayEmpty;
  return words().sayWatching(current.value.service_count);
});

function dateLabel(value: string | null): string {
  if (!value) return words().unused;
  return new Date(value).toLocaleString(intlLocale(), { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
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
    toasts.error(words().createFailed);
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
    toasts.success(words().revoked(key.label || words().unnamed));
    await loadKeys();
  } catch {
    toasts.error(words().revokeFailed);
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
    toasts.error(words().copyFailed);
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
      <p class="dash-note">{{ words().intro }}</p>
    </div>
  </section>

  <section v-if="current" class="setup-card setup-steps dash-rise" style="--rise-delay: 120ms" aria-labelledby="steps-title">
    <div class="dash-section-head"><h2 id="steps-title">{{ words().stepsTitle }}</h2></div>
    <ol class="setup-flow">
      <li>
        <h3>{{ words().step1 }}</h3>
        <p class="setup-note">{{ words().step1Note }}</p>
          <div v-if="issued" class="setup-issued" role="status">
            <p><strong>{{ words().ready }}</strong> {{ words().readyNote }}</p>
            <div class="setup-token">
              <code>{{ issued.token }}</code>
              <button type="button" class="dash-btn dash-btn--quiet" @click="copy('token', issued.token)">{{ copied === "token" ? words().copied : words().copy }}</button>
            </div>
            <button type="button" class="dash-link setup-dismiss" @click="issued = null">{{ words().hide }}</button>
          </div>
          <form v-if="workspace.canManageKeys" class="setup-create" @submit.prevent="createKey">
            <label for="key-label">{{ words().keyName }}</label>
            <div>
              <input id="key-label" v-model="label" maxlength="64" :placeholder="words().keyPlaceholder" autocomplete="off" />
              <button type="submit" class="dash-btn" :disabled="creating">{{ creating ? words().creating : words().create }}</button>
            </div>
          </form>
          <p v-else class="setup-empty">{{ words().ownerOnly }}</p>
      </li>
      <li>
        <h3>{{ words().step2 }}</h3>
        <div class="setup-modes" role="radiogroup" :aria-label="words().modeLabel">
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
            <button type="button" class="dash-btn dash-btn--quiet" @click="copy(block.id, block.body)">{{ copied === block.id ? words().copied : words().copy }}</button>
          </div>
        </div>
      </li>
      <li>
        <h3>{{ words().step3 }}</h3>
        <p class="setup-check" :data-state="checkState" role="status" aria-live="polite">
          <span v-if="checkState === 'waiting'" class="setup-pulse" aria-hidden="true"></span>
          <svg v-else-if="checkState === 'connected'" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 5 5 9-10" /></svg>
          {{ checkText }}
        </p>
        <div class="setup-check-actions">
          <button v-if="checkState === 'waiting'" type="button" class="dash-btn dash-btn--quiet" @click="check.stop()">{{ words().stopCheck }}</button>
          <button v-else type="button" class="dash-btn" @click="startCheck">{{ checkState === "idle" ? words().check : words().recheck }}</button>
          <RouterLink v-if="checkState === 'connected'" class="dash-link" to="/genel-durum">{{ words().toOverview }} <span class="dash-arrow" aria-hidden="true">→</span></RouterLink>
        </div>
      </li>
    </ol>

    <details class="setup-advanced">
      <summary>{{ words().advanced }}</summary>
      <div class="setup-advanced-body">
        <h3 class="setup-subhead">{{ words().envTitle }}</h3>
        <p v-if="locale === 'tr'" class="setup-note">Ayarlar ölçümleri <code>{{ DEFAULT_ENVIRONMENT }}</code> ortamı olarak gönderir. Test ortamınızı ayrı görmek için <code>deployment.environment.name</code> değerini örneğin <code>staging</code> yapın. Küçük harf, rakam ve tire kullanın.</p>
        <p v-else class="setup-note">The settings send measurements as the <code>{{ DEFAULT_ENVIRONMENT }}</code> environment. To see a test environment separately, set <code>deployment.environment.name</code> to something like <code>staging</code>. Use lowercase letters, numbers and hyphens.</p>
        <h3 class="setup-subhead">{{ words().releasesTitle }}</h3>
        <p class="setup-note">{{ words().releasesNote }}</p>
        <div class="setup-snippet">
          <pre><code>{{ deploySnippet }}</code></pre>
          <button type="button" class="dash-btn dash-btn--quiet" @click="copy('deploy', deploySnippet)">{{ copied === "deploy" ? words().copied : words().copy }}</button>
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
      <p class="setup-usage">{{ words().watching(usageLabel(current)) }}</p>
      <p class="setup-note">{{ words().noLimit }}</p>
      <ul v-if="current.services.length" class="setup-services">
        <li v-for="item in current.services" :key="`${item.environment}/${item.service}`">
          <strong>{{ item.service }}</strong>
        </li>
      </ul>
      <p v-else class="setup-empty">{{ words().noServices }}</p>
      <RouterLink v-if="current.plan === 'free' && !workspace.isSuperuser" class="dash-link" :to="UPGRADE_PATH">{{ words().upgrade }} <span class="dash-arrow" aria-hidden="true">→</span></RouterLink>
    </section>

    <section class="setup-card dash-rise" style="--rise-delay: 200ms" aria-labelledby="keys-title">
      <div class="dash-section-head"><h2 id="keys-title">{{ words().keys }}</h2><span class="setup-count">{{ words().active(activeKeys.length) }}</span></div>
      <p v-if="keysFailed" class="setup-error" role="alert">{{ words().keysFailed }}</p>
      <ul v-else-if="keys.length" class="setup-keys">
        <li v-for="key in keys" :key="key.id" :class="{ 'setup-key--revoked': !key.active }">
          <div>
            <strong>{{ key.label || words().unnamed }}</strong>
            <span><code>snt_{{ key.prefix }}_…</code> · {{ key.active ? words().lastUsed(dateLabel(key.last_used_at)) : words().revokedLabel }}</span>
          </div>
          <button v-if="key.active && workspace.canManageKeys" type="button" class="dash-btn dash-btn--quiet" @click="revoking = key">{{ words().revoke }}</button>
        </li>
      </ul>
      <p v-else class="setup-empty">{{ words().noKeys }}</p>
    </section>
  </div>


  <p v-if="!current && workspace.failed" class="setup-error" role="alert">{{ words().projectFailed }}</p>

  <ConfirmDialog :open="Boolean(revoking)" :title="words().revokeTitle" :confirm-label="words().revokeConfirm" @confirm="revokeConfirmed" @cancel="revoking = null">
    {{ words().revokeBody }}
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
.setup-advanced summary { color: var(--color-heading); font-size: 15px; font-weight: 650; cursor: pointer; transition: color 170ms ease; }
@media (hover: hover) { .setup-advanced summary:hover { color: var(--color-link); } }
.setup-advanced-body { display: grid; grid-template-columns: minmax(0, 1fr); gap: 10px; min-width: 0; margin-top: 12px; }
.setup-steps code, .setup-keys code { font-size: 12.5px; }
/* Long commands scroll inside the block instead of widening the page. */
.setup-steps { min-width: 0; }
.setup-snippet { position: relative; min-width: 0; max-width: 100%; }
.setup-subhead { margin: 8px 0 0; color: var(--color-heading); font-size: 16px; font-weight: 650; }
.setup-note { margin: 0; font-size: 14px; line-height: 1.6; }
.setup-snippet pre { margin: 0; overflow-x: auto; white-space: pre; overflow-wrap: normal; padding: 18px 120px 18px 20px; border-radius: 12px; background: var(--color-scene); color: var(--color-band-ink); font-size: 13px; line-height: 1.6; }
.setup-snippet .dash-btn { position: absolute; top: 10px; right: 10px; }
@media (max-width: 900px) {
  .setup-grid { grid-template-columns: 1fr; }
  .setup-flow > li { padding-left: 40px; }
  .setup-snippet pre { padding: 58px 16px 16px; }
}
</style>
