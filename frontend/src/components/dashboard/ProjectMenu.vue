<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";

import { useExclusiveMenu } from "../../composables/exclusive-menu";
import { useToastStore } from "../../stores/toast";
import { useWorkspaceStore } from "../../stores/workspace";
import { TelemetryApiError } from "../../telemetry/types";
import { planLabels, projectLimitOffer, projectMessage, projectUsageLabel } from "../../workspace/plan";
import type { WorkspaceSummary } from "../../workspace/types";
import ConfirmDialog from "./ConfirmDialog.vue";
import { defineCopy } from "../../i18n";

const copy = defineCopy({
  tr: {
    demo: "Demo ortamı", all: "Tüm projeler", mine: "Projelerim", projects: "Projeler", newProject: "Yeni proje",
    renameItem: (name: string) => `${name} adını değiştir`, rename: "Adını değiştir", setupKeys: "Kurulum ve anahtarlar",
    reset: "Projeyi yeniden kur", renameTitle: "Proje adını değiştir", saving: "Kaydediliyor…", create: "Projeyi oluştur", save: "Kaydet",
    name: "Proje adı", namePlaceholder: "Örneğin Mağaza API",
    createHint: "Proje ücretsiz planla açılır. Ardından kurulum sayfasında anahtarını oluşturursunuz.",
    limitTitle: "Proje sınırına ulaştınız", resetTitle: "Proje yeniden kurulsun mu?", resetting: "Sıfırlanıyor…", resetConfirm: "Evet, yeniden kur",
    resetBody: (name: string) => `${name} projesinin bütün anahtarları iptal edilir ve servis listesi boşaltılır. Geçmiş ölçümler ve olaylar silinmez, saklama süresi dolunca kendiliğinden kalkar. Anahtar iptali geri alınamaz.`,
    renamed: "Proje adı güncellendi.",
    resetDone: (keys: number, services: number) => `Proje sıfırlandı. ${keys} anahtar iptal edildi, ${services} servis kaydı boşaltıldı.`,
  },
  en: {
    demo: "Demo environment", all: "All projects", mine: "My projects", projects: "Projects", newProject: "New project",
    renameItem: (name: string) => `Rename ${name}`, rename: "Rename", setupKeys: "Setup and keys",
    reset: "Reset project", renameTitle: "Rename project", saving: "Saving…", create: "Create project", save: "Save",
    name: "Project name", namePlaceholder: "For example, Store API",
    createHint: "New projects start on the Free plan. You'll create the project's key on the setup page next.",
    limitTitle: "Project limit reached", resetTitle: "Reset this project", resetting: "Resetting…", resetConfirm: "Yes, reset it",
    resetBody: (name: string) => `All of ${name}'s keys will be revoked and its service list cleared. Past measurements and incidents stay until their retention period ends. Revoked keys can't be restored.`,
    renamed: "Project renamed.",
    resetDone: (keys: number, services: number) => `Project reset. ${keys === 1 ? "1 key" : `${keys} keys`} revoked, ${services === 1 ? "1 service" : `${services} services`} cleared.`,
  },
});

const workspace = useWorkspaceStore();
const toasts = useToastStore();
const router = useRouter();

const open = ref(false);
useExclusiveMenu(open);
const root = ref<HTMLElement | null>(null);
const trigger = ref<HTMLButtonElement | null>(null);
const nameDialog = ref<"create" | "rename" | null>(null);
const nameValue = ref("");
const renameSlug = ref<string | null>(null);
const nameError = ref("");
const busy = ref(false);
const resetOpen = ref(false);
const limitOpen = ref(false);

const current = computed(() => workspace.current);
const projectName = (item: { slug: string; name: string }) => (item.slug === "demo" ? copy().demo : item.name);
const detail = computed(() => (current.value ? projectName(current.value) : ""));
const listLabel = computed(() => (workspace.isSuperuser ? copy().all : copy().mine));
const projects = computed<WorkspaceSummary[]>(() => workspace.available);
const projectUsage = computed(() => (workspace.account && !workspace.isSuperuser ? projectUsageLabel(workspace.account) : ""));
const limitOffer = computed(() => projectLimitOffer(workspace.account?.plan ?? "free"));

/** At the limit the menu item itself becomes the offer: "Premium'a yükseltin" for free, contact for premium. */
const offerInMenu = computed(() => workspace.projectLimitReached && !workspace.isSuperuser);
/** At the plan's project limit the menu offers an upgrade instead of the name field. */
function askNewProject() {
  if (workspace.projectLimitReached && !workspace.isSuperuser) {
    close();
    limitOpen.value = true;
    return;
  }
  askName("create");
}
function followLimitOffer() {
  limitOpen.value = false;
  void router.push(limitOffer.value.to);
}

function toggle() { open.value = !open.value; }

// A long list fades at the bottom while more projects are below, so it reads as scrollable.
const moreBelow = ref(false);
function measureList(event?: Event) {
  const list = (event?.target as HTMLElement | undefined) ?? document.querySelector<HTMLElement>("#project-menu-panel .project-list");
  moreBelow.value = Boolean(list && list.scrollHeight - list.scrollTop - list.clientHeight > 4);
}
watch(open, (value) => { if (value) void nextTick(() => measureList()); });
function close(returnFocus = false) {
  open.value = false;
  if (returnFocus) void nextTick(() => trigger.value?.focus());
}
function choose(slug: string) { close(); workspace.select(slug); }
function openSetup() { close(); void router.push("/kurulum"); }

function askName(kind: "create" | "rename", item?: { slug: string; name: string }) {
  close();
  nameDialog.value = kind;
  const target = item ?? current.value;
  renameSlug.value = kind === "rename" ? target?.slug ?? null : null;
  nameValue.value = kind === "rename" ? target?.name ?? "" : "";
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
    else { await workspace.rename(name, renameSlug.value ?? undefined); nameDialog.value = null; toasts.success(copy().renamed); }
  } catch (error) {
    const code = error instanceof TelemetryApiError ? error.code : "";
    if (code === "project_limit_reached") {
      nameDialog.value = null;
      limitOpen.value = true;
      return;
    }
    nameError.value = projectMessage(code);
  } finally {
    busy.value = false;
  }
}

async function confirmReset() {
  if (busy.value) return;
  busy.value = true;
  try {
    const result = await workspace.resetCurrent();
    toasts.success(copy().resetDone(result.revoked_keys, result.cleared_services));
    resetOpen.value = false;
    void router.push("/kurulum");
  } catch (error) {
    resetOpen.value = false;
    toasts.error(projectMessage(error instanceof TelemetryApiError ? error.code : ""));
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
      <span class="project-text">
        <strong>{{ copy().projects }}</strong>
        <small>{{ detail }}</small>
      </span>
      <svg class="project-chevron" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m8 9 4-4 4 4M16 15l-4 4-4-4" /></svg>
    </button>
    <button type="button" class="project-new" :title="copy().newProject" :aria-label="copy().newProject" @click="askNewProject">
      <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M12 5v14M5 12h14" /></svg><span>{{ copy().newProject }}</span>
    </button>

    <div v-if="open" id="project-menu-panel" class="project-panel">
      <p class="project-head">{{ listLabel }}</p>
      <ul class="project-list" :class="{ 'has-more': moreBelow }" @scroll.passive="measureList">
        <li v-for="item in projects" :key="item.slug" class="project-row">
          <button type="button" class="project-option" :aria-current="item.slug === current.slug ? 'true' : undefined" @click="choose(item.slug)">
            <span class="project-option-text">{{ projectName(item) }} <small>· {{ planLabels[item.plan] }}</small></span>
            <svg v-if="item.slug === current.slug" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 5 5 9-10" /></svg>
          </button>
          <button v-if="workspace.canRename(item)" type="button" class="project-edit" :aria-label="copy().renameItem(projectName(item))" :title="copy().rename" @click="askName('rename', item)">
            <svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20h4L19 9l-4-4L4 16v4ZM13.5 6.5l4 4" /></svg>
          </button>
        </li>
      </ul>
      <div class="project-divider" role="separator"></div>
      <button v-if="offerInMenu" type="button" class="project-action project-action--offer" @click="close(); followLimitOffer()">
        <svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M5 12l7-7 7 7" /></svg>{{ limitOffer.action }}<small v-if="projectUsage" class="project-usage">{{ projectUsage }}</small>
      </button>
      <button v-else type="button" class="project-action" @click="askNewProject">{{ copy().newProject }}<small v-if="projectUsage" class="project-usage">{{ projectUsage }}</small></button>
      <button type="button" class="project-action" @click="openSetup">{{ copy().setupKeys }}</button>
      <template v-if="workspace.canManageProject">
        <button type="button" class="project-action" @click="askName('rename')">{{ copy().rename }}</button>
        <button type="button" class="project-action project-action--quiet" @click="close(); resetOpen = true">{{ copy().reset }}</button>
      </template>
    </div>

    <ConfirmDialog :open="nameDialog !== null" :title="nameDialog === 'create' ? copy().newProject : copy().renameTitle" :confirm-label="busy ? copy().saving : nameDialog === 'create' ? copy().create : copy().save" @confirm="submitName" @cancel="nameDialog = null">
      <label class="project-field" for="project-name">{{ copy().name }}
        <input id="project-name" v-model="nameValue" autofocus maxlength="96" autocomplete="off" :placeholder="copy().namePlaceholder" :aria-invalid="Boolean(nameError)" aria-describedby="project-name-error" @keydown.enter.prevent="submitName" @input="nameError = ''" />
      </label>
      <p v-if="nameDialog === 'create'" class="project-hint">{{ copy().createHint }}</p>
      <p v-if="nameError" id="project-name-error" class="project-error" role="alert">{{ nameError }}</p>
    </ConfirmDialog>

    <ConfirmDialog :open="limitOpen" :title="copy().limitTitle" :confirm-label="limitOffer.action" @confirm="followLimitOffer" @cancel="limitOpen = false">
      {{ limitOffer.message }}
    </ConfirmDialog>

    <ConfirmDialog :open="resetOpen" :title="copy().resetTitle" :confirm-label="busy ? copy().resetting : copy().resetConfirm" @confirm="confirmReset" @cancel="resetOpen = false">
      {{ copy().resetBody(projectName(current)) }}
    </ConfirmDialog>
  </div>
</template>

<style scoped>
.project-menu { position: relative; z-index: 70; display: flex; align-items: center; gap: 8px; margin-right: auto; min-width: 0; }
.project-new { display: inline-flex; flex: none; min-height: 48px; align-items: center; gap: 6px; padding: 0 14px; border: 1px dashed var(--color-control-line); border-radius: 12px; background: transparent; color: var(--color-heading); font-size: 14px; font-weight: 600; cursor: pointer; transition: border-color 170ms ease, background-color 170ms ease; }
@media (hover: hover) { .project-new:hover { border-style: solid; background: var(--color-surface-alt); } }
.project-new:focus-visible { outline: 3px solid var(--color-focus); outline-offset: 2px; }
.project-trigger { display: flex; max-width: 340px; min-height: 48px; align-items: center; gap: 10px; padding: 6px 12px; border: 1px solid var(--color-line); border-radius: 12px; background: var(--color-card); color: var(--color-heading); text-align: left; cursor: pointer; transition: border-color 170ms ease, background-color 170ms ease; }
.project-trigger[aria-expanded="true"] { border-color: var(--color-control-line); background: var(--color-surface-alt); }
@media (hover: hover) { .project-trigger:hover { border-color: var(--color-control-line); background: var(--color-surface-alt); } }
.project-trigger:focus-visible, .project-option:focus-visible, .project-action:focus-visible { outline: 3px solid var(--color-focus); outline-offset: 2px; }
.project-text { display: grid; min-width: 0; gap: 1px; }
.project-text strong { overflow: hidden; font-size: 14px; font-weight: 650; text-overflow: ellipsis; white-space: nowrap; }
.project-text small { overflow: hidden; color: var(--color-muted); font-size: 12px; text-overflow: ellipsis; white-space: nowrap; }
.project-chevron { flex: none; margin-left: 4px; color: var(--color-muted); }
.project-panel { position: absolute; top: calc(100% + 8px); left: 0; width: 290px; padding: 6px; border: 1px solid var(--color-line); border-radius: 12px; background: var(--color-card); box-shadow: 0 14px 30px rgba(22, 36, 53, .16); animation: dash-pop 180ms cubic-bezier(.2, .8, .2, 1); }
.project-head { margin: 6px 10px 6px; color: var(--color-muted); font-size: 12px; font-weight: 650; }
.project-list { display: grid; max-height: 260px; margin: 0; padding: 0; overflow-y: auto; list-style: none; }
.project-list.has-more { mask-image: linear-gradient(to bottom, #000 calc(100% - 36px), transparent); }
.project-option, .project-action { display: flex; width: 100%; min-height: 40px; align-items: center; gap: 10px; padding: 0 10px; border: 0; border-radius: 7px; background: transparent; color: var(--color-ink); font-size: 14px; font-weight: 600; text-align: left; cursor: pointer; }
@media (hover: hover) { .project-option:hover, .project-action:hover { background: var(--color-surface-alt); } }
.project-option[aria-current="true"] { background: var(--color-surface-alt); }
.project-option svg { margin-left: auto; color: var(--color-link); }
.project-row { display: flex; align-items: center; gap: 2px; }
.project-row .project-option { flex: 1; min-width: 0; }
.project-edit { display: grid; flex: none; width: 34px; height: 34px; place-items: center; border: 0; border-radius: 7px; background: transparent; color: var(--color-muted); cursor: pointer; opacity: .7; }
@media (hover: hover) { .project-edit:hover { background: var(--color-surface-alt); color: var(--color-heading); opacity: 1; } }
.project-edit:focus-visible { outline: 3px solid var(--color-focus); outline-offset: 2px; opacity: 1; }
.project-option-text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.project-option-text small { color: var(--color-muted); font-size: 12px; font-weight: 500; }
.project-action--offer { color: var(--color-link); }
.project-action--quiet { color: var(--color-muted); }
.project-usage { margin-left: auto; color: var(--color-muted); font-size: 12px; font-weight: 500; }
.project-divider { height: 1px; margin: 6px 4px; background: var(--color-line); }
.project-field { display: grid; gap: 7px; color: var(--color-heading); font-size: 14px; font-weight: 600; }
.project-field input { min-height: 44px; padding: 0 12px; border: 1px solid var(--color-control-line); border-radius: 8px; background: var(--color-control); color: var(--color-ink); font-size: 15px; }
.project-field input:focus { border-color: var(--color-primary); outline: 3px solid var(--color-focus); outline-offset: 1px; }
.project-hint { margin: 10px 0 0; font-size: 13px; }
.project-error { margin: 10px 0 0; color: var(--color-error-ink, #b42318); font-size: 13px; font-weight: 600; }
@container (max-width: 820px) { .project-new { width: 48px; justify-content: center; padding: 0; } .project-new span { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; } }
/* On a phone the button names the current project instead of the word "Projeler". */
@media (max-width: 720px) { .project-text strong { display: none; } .project-text small { color: var(--color-heading); font-size: 14px; font-weight: 650; } .project-trigger { max-width: 200px; } }
@media (prefers-reduced-motion: reduce) { .project-panel { animation: none; } }
</style>
