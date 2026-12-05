<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from "vue";
import { useRouter } from "vue-router";

import { useWorkspaceStore } from "../../stores/workspace";
import { TelemetryApiError } from "../../telemetry/types";
import { planLabels, projectMessage, usageLabel } from "../../workspace/plan";
import type { WorkspaceSummary } from "../../workspace/types";
import ConfirmDialog from "./ConfirmDialog.vue";

const workspace = useWorkspaceStore();
const router = useRouter();

const open = ref(false);
const root = ref<HTMLElement | null>(null);
const trigger = ref<HTMLButtonElement | null>(null);
const nameDialog = ref<"create" | "rename" | null>(null);
const nameValue = ref("");
const nameError = ref("");
const busy = ref(false);
const resetOpen = ref(false);
const notice = ref("");

const current = computed(() => workspace.current);
const projectName = (item: { slug: string; name: string }) => (item.slug === "demo" ? "Demo ortamı" : item.name);
const initial = (item: { slug: string; name: string }) => projectName(item).trim().charAt(0).toLocaleUpperCase("tr-TR") || "P";
const detail = computed(() => {
  const item = current.value;
  if (!item) return "";
  return `${item.default_environment ?? "veri bekleniyor"} · ${usageLabel(item)}`;
});
const listLabel = computed(() => (workspace.isSuperuser ? "Tüm projeler" : "Projelerim"));
const projects = computed<WorkspaceSummary[]>(() => workspace.available);

function toggle() { open.value = !open.value; }
function close(returnFocus = false) {
  open.value = false;
  if (returnFocus) void nextTick(() => trigger.value?.focus());
}
function choose(slug: string) { close(); workspace.select(slug); }
function openSetup() { close(); void router.push("/kurulum"); }

function askName(kind: "create" | "rename") {
  close();
  nameDialog.value = kind;
  nameValue.value = kind === "rename" ? current.value?.name ?? "" : "";
  nameError.value = "";
  // Renaming usually replaces the whole name, so it starts selected.
  if (kind === "rename") void nextTick(() => (document.getElementById("project-name") as HTMLInputElement | null)?.select());
}

async function submitName() {
  if (busy.value) return;
  const name = nameValue.value.trim();
  if (!name || name.length > 96) { nameError.value = projectMessage("workspace_name_invalid"); return; }
  busy.value = true;
  try {
    if (nameDialog.value === "create") await workspace.create(name);
    else { await workspace.rename(name); nameDialog.value = null; notice.value = "Proje adı güncellendi."; }
  } catch (error) {
    nameError.value = projectMessage(error instanceof TelemetryApiError ? error.code : "");
  } finally {
    busy.value = false;
  }
}

async function confirmReset() {
  if (busy.value) return;
  busy.value = true;
  try {
    const result = await workspace.resetCurrent();
    notice.value = `Proje sıfırlandı. ${result.revoked_keys} anahtar iptal edildi, ${result.cleared_services} servis kaydı boşaltıldı.`;
    resetOpen.value = false;
    void router.push("/kurulum");
  } catch (error) {
    resetOpen.value = false;
    notice.value = projectMessage(error instanceof TelemetryApiError ? error.code : "");
  } finally {
    busy.value = false;
  }
}

function handleOutside(event: PointerEvent) {
  if (open.value && event.target instanceof Node && !root.value?.contains(event.target)) close();
}
function handleKeydown(event: KeyboardEvent) {
  if (event.key === "Escape" && open.value) close(true);
}
onMounted(() => {
  document.addEventListener("pointerdown", handleOutside);
  document.addEventListener("keydown", handleKeydown);
});
onBeforeUnmount(() => {
  document.removeEventListener("pointerdown", handleOutside);
  document.removeEventListener("keydown", handleKeydown);
});
</script>

<template>
  <div v-if="current" ref="root" class="project-menu">
    <button ref="trigger" type="button" class="project-trigger" aria-haspopup="true" aria-controls="project-menu-panel" :aria-expanded="open" @click="toggle">
      <span class="project-badge" aria-hidden="true">{{ initial(current) }}</span>
      <span class="project-text">
        <strong>{{ projectName(current) }}</strong>
        <small>{{ detail }}</small>
      </span>
      <svg class="project-chevron" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m8 9 4-4 4 4M16 15l-4 4-4-4" /></svg>
    </button>

    <div v-if="open" id="project-menu-panel" class="project-panel">
      <p class="project-head">{{ listLabel }}</p>
      <ul class="project-list">
        <li v-for="item in projects" :key="item.slug">
          <button type="button" class="project-option" :aria-current="item.slug === current.slug ? 'true' : undefined" @click="choose(item.slug)">
            <span class="project-badge project-badge--small" aria-hidden="true">{{ initial(item) }}</span>
            <span class="project-option-text">{{ projectName(item) }} <small>· {{ planLabels[item.plan] }}</small></span>
            <svg v-if="item.slug === current.slug" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 5 5 9-10" /></svg>
          </button>
        </li>
      </ul>
      <div class="project-divider" role="separator"></div>
      <button type="button" class="project-action" @click="askName('create')">Yeni proje</button>
      <button type="button" class="project-action" @click="openSetup">Kurulum ve anahtarlar</button>
      <template v-if="workspace.canManageProject">
        <button type="button" class="project-action" @click="askName('rename')">Adını değiştir</button>
        <button type="button" class="project-action project-action--quiet" @click="close(); resetOpen = true">Projeyi yeniden kur</button>
      </template>
    </div>

    <p v-if="notice" class="sr-only" role="status">{{ notice }}</p>

    <ConfirmDialog :open="nameDialog !== null" :title="nameDialog === 'create' ? 'Yeni proje' : 'Proje adını değiştir'" :confirm-label="busy ? 'Kaydediliyor…' : nameDialog === 'create' ? 'Projeyi oluştur' : 'Kaydet'" @confirm="submitName" @cancel="nameDialog = null">
      <label class="project-field" for="project-name">Proje adı
        <input id="project-name" v-model="nameValue" autofocus maxlength="96" autocomplete="off" placeholder="Örneğin Mağaza API" :aria-invalid="Boolean(nameError)" aria-describedby="project-name-error" @keydown.enter.prevent="submitName" @input="nameError = ''" />
      </label>
      <p v-if="nameDialog === 'create'" class="project-hint">Proje ücretsiz planla açılır. Ardından kurulum sayfasında anahtarını oluşturursunuz.</p>
      <p v-if="nameError" id="project-name-error" class="project-error" role="alert">{{ nameError }}</p>
    </ConfirmDialog>

    <ConfirmDialog :open="resetOpen" title="Proje yeniden kurulsun mu?" :confirm-label="busy ? 'Sıfırlanıyor…' : 'Evet, yeniden kur'" @confirm="confirmReset" @cancel="resetOpen = false">
      {{ projectName(current) }} projesinin bütün anahtarları iptal edilir ve servis listesi boşaltılır. Böylece plan hakkınızı farklı servislerle kullanabilirsiniz. Geçmiş ölçümler ve olaylar silinmez, saklama süresi dolunca kendiliğinden kalkar. Anahtar iptali geri alınamaz.
    </ConfirmDialog>
  </div>
</template>

<style scoped>
.project-menu { position: relative; z-index: 70; margin-right: auto; min-width: 0; }
.project-trigger { display: flex; max-width: 340px; min-height: 48px; align-items: center; gap: 10px; padding: 6px 12px 6px 7px; border: 1px solid var(--color-line); border-radius: 12px; background: var(--color-card); color: var(--color-heading); text-align: left; cursor: pointer; transition: border-color 170ms ease, background-color 170ms ease; }
.project-trigger:hover, .project-trigger[aria-expanded="true"] { border-color: var(--color-control-line); background: var(--color-surface-alt); }
.project-trigger:focus-visible, .project-option:focus-visible, .project-action:focus-visible { outline: 3px solid var(--color-focus); outline-offset: 2px; }
.project-badge { display: grid; flex: none; width: 32px; height: 32px; place-items: center; border-radius: 8px; background: var(--color-sentinel-surface); color: var(--color-link); font-size: 14px; font-weight: 750; }
.project-badge--small { width: 24px; height: 24px; border-radius: 6px; font-size: 12px; }
.project-text { display: grid; min-width: 0; gap: 1px; }
.project-text strong { overflow: hidden; font-size: 14px; font-weight: 650; text-overflow: ellipsis; white-space: nowrap; }
.project-text small { overflow: hidden; color: var(--color-muted); font-size: 12px; text-overflow: ellipsis; white-space: nowrap; }
.project-chevron { flex: none; margin-left: 4px; color: var(--color-muted); }
.project-panel { position: absolute; top: calc(100% + 8px); left: 0; width: 290px; padding: 6px; border: 1px solid var(--color-line); border-radius: 12px; background: var(--color-card); box-shadow: 0 14px 30px rgba(22, 36, 53, .16); animation: dash-pop 180ms cubic-bezier(.2, .8, .2, 1); }
.project-head { margin: 6px 10px 6px; color: var(--color-muted); font-size: 12px; font-weight: 650; }
.project-list { display: grid; max-height: 260px; margin: 0; padding: 0; overflow-y: auto; list-style: none; }
.project-option, .project-action { display: flex; width: 100%; min-height: 40px; align-items: center; gap: 10px; padding: 0 10px; border: 0; border-radius: 7px; background: transparent; color: var(--color-ink); font-size: 14px; font-weight: 600; text-align: left; cursor: pointer; }
.project-option:hover, .project-action:hover { background: var(--color-surface-alt); }
.project-option[aria-current="true"] { background: var(--color-surface-alt); }
.project-option svg { margin-left: auto; color: var(--color-link); }
.project-option-text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.project-option-text small { color: var(--color-muted); font-size: 12px; font-weight: 500; }
.project-action--quiet { color: var(--color-muted); }
.project-divider { height: 1px; margin: 6px 4px; background: var(--color-line); }
.project-field { display: grid; gap: 7px; color: var(--color-heading); font-size: 14px; font-weight: 600; }
.project-field input { min-height: 44px; padding: 0 12px; border: 1px solid var(--color-control-line); border-radius: 8px; background: var(--color-control); color: var(--color-ink); font-size: 15px; }
.project-field input:focus { border-color: var(--color-primary); outline: 3px solid var(--color-focus); outline-offset: 1px; }
.project-hint { margin: 10px 0 0; font-size: 13px; }
.project-error { margin: 10px 0 0; color: var(--color-error-ink, #b42318); font-size: 13px; font-weight: 600; }
@media (max-width: 720px) { .project-text small { display: none; } .project-trigger { max-width: 200px; } }
@media (prefers-reduced-motion: reduce) { .project-panel { animation: none; } }
</style>
