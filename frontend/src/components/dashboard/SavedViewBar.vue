<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { defineCopy } from "../../i18n";
import { sameFilter } from "../../incidents/list-tools";
import type { SavedViewFilter } from "../../people/service";
import { usePeopleStore } from "../../stores/people";
import { useToastStore } from "../../stores/toast";
import ConfirmDialog from "./ConfirmDialog.vue";

/* Save, update, rename and delete the Olaylar filter as a personal view (spec dashboard-saved-views-and-ownership, AC6). */
const props = defineProps<{ filter: SavedViewFilter }>();
const emit = defineEmits<{ removed: [] }>();

const copy = defineCopy({
  tr: {
    save: "Görünüm olarak kaydet", update: "Görünümü güncelle", rename: "Yeniden adlandır", remove: "Sil", view: "Görünüm",
    nameTitle: "Görünüme ad verin", renameTitle: "Görünümü yeniden adlandırın", name: "Ad", namePlaceholder: "Örneğin kritik ödeme olayları",
    nameNote: "Görünüm yalnızca size görünür ve sol menüde Olaylar'ın altında listelenir.", cancel: "Vazgeç", confirm: "Kaydet",
    saved: (name: string) => `"${name}" kaydedildi.`, updated: "Görünüm güncellendi.", removed: "Görünüm silindi.",
    removeTitle: (name: string) => `"${name}" silinsin mi?`, removeConfirm: "Evet, sil", removeNote: "Yalnızca bu kayıtlı filtre silinir, olaylar etkilenmez.",
    taken: "Bu adla bir görünüm zaten var.", limit: "En fazla 20 görünüm kaydedebilirsiniz.", failed: "Görünüm kaydedilemedi, yeniden deneyin.",
  },
  en: {
    save: "Save as view", update: "Update view", rename: "Rename", remove: "Delete", view: "View",
    nameTitle: "Name this view", renameTitle: "Rename the view", name: "Name", namePlaceholder: "For example critical payment incidents",
    nameNote: "Only you see the view. It is listed under Incidents in the side menu.", cancel: "Cancel", confirm: "Save",
    saved: (name: string) => `"${name}" saved.`, updated: "View updated.", removed: "View deleted.",
    removeTitle: (name: string) => `Delete "${name}"?`, removeConfirm: "Yes, delete", removeNote: "Only this saved filter is deleted. Incidents stay as they are.",
    taken: "A view with this name already exists.", limit: "You can save up to 20 views.", failed: "Couldn't save the view, try again.",
  },
});

const route = useRoute();
const router = useRouter();
const people = usePeopleStore();
const toasts = useToastStore();
const active = computed(() => people.views.find((item) => item.id === route.query.gorunum) ?? null);
const dirty = computed(() => Boolean(active.value) && !sameFilter(active.value!.filter, props.filter));

const dialog = ref<HTMLDialogElement | null>(null);
const input = ref<HTMLInputElement | null>(null);
const mode = ref<"save" | "rename">("save");
const name = ref("");
const busy = ref(false);
const confirmRemove = ref(false);

function ask(next: "save" | "rename") {
  mode.value = next;
  name.value = next === "rename" ? active.value?.name ?? "" : "";
  dialog.value?.showModal();
  void nextTick(() => input.value?.focus());
}
function fail(error: unknown) {
  const code = (error as { code?: string })?.code;
  toasts.error(code === "saved_view_name_taken" ? copy().taken : code === "saved_view_limit_reached" ? copy().limit : copy().failed);
}
async function submit() {
  const value = name.value.trim();
  if (!value) return;
  busy.value = true;
  try {
    if (mode.value === "rename" && active.value) {
      await people.saveView(value, active.value.filter, active.value.id);
      toasts.success(copy().updated);
    } else {
      const saved = await people.saveView(value, props.filter);
      toasts.success(copy().saved(saved.name));
      void router.replace({ name: "incidents", params: route.params, query: { gorunum: saved.id } });
    }
    dialog.value?.close();
  } catch (error) {
    fail(error);
  } finally {
    busy.value = false;
  }
}
async function update() {
  if (!active.value) return;
  try {
    await people.saveView(active.value.name, props.filter, active.value.id);
    toasts.success(copy().updated);
  } catch (error) {
    fail(error);
  }
}
async function remove() {
  const view = active.value;
  confirmRemove.value = false;
  if (!view) return;
  try {
    await people.removeView(view.id);
    toasts.success(copy().removed);
    emit("removed");
    void router.replace({ name: "incidents", params: route.params });
  } catch {
    toasts.error(copy().failed);
  }
}
// A link to a view that no longer exists drops the query instead of showing a stale name.
watch(() => [route.query.gorunum, people.views.length] as const, ([id]) => {
  if (typeof id === "string" && people.views.length && !active.value) void router.replace({ name: "incidents", params: route.params });
});
</script>

<template>
  <div class="view-bar">
    <template v-if="active">
      <span class="view-name"><small>{{ copy().view }}</small><strong>{{ active.name }}</strong></span>
      <button v-if="dirty" type="button" class="dash-btn dash-btn--secondary dash-btn--sm" @click="update">{{ copy().update }}</button>
      <button type="button" class="dash-btn dash-btn--ghost dash-btn--sm" @click="ask('rename')">{{ copy().rename }}</button>
      <button type="button" class="dash-btn dash-btn--ghost dash-btn--sm" @click="confirmRemove = true">{{ copy().remove }}</button>
    </template>
    <button v-else type="button" class="dash-btn dash-btn--ghost dash-btn--sm view-save" @click="ask('save')">
      <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M4 2.5h8v11l-4-2.6-4 2.6z" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round" /></svg>
      {{ copy().save }}
    </button>
    <dialog ref="dialog" class="view-dialog" aria-labelledby="view-dialog-title">
      <form @submit.prevent="submit">
        <h2 id="view-dialog-title">{{ mode === "rename" ? copy().renameTitle : copy().nameTitle }}</h2>
        <label class="view-field">
          <span>{{ copy().name }}</span>
          <input ref="input" v-model="name" type="text" maxlength="48" required :placeholder="copy().namePlaceholder" />
        </label>
        <p class="dash-note">{{ copy().nameNote }}</p>
        <div class="view-actions">
          <button type="button" class="dash-btn dash-btn--ghost" @click="dialog?.close()">{{ copy().cancel }}</button>
          <button type="submit" class="dash-btn" :disabled="busy || !name.trim()">{{ copy().confirm }}</button>
        </div>
      </form>
    </dialog>
    <ConfirmDialog :open="confirmRemove" :title="active ? copy().removeTitle(active.name) : ''" :confirm-label="copy().removeConfirm" @confirm="remove" @cancel="confirmRemove = false">
      <p>{{ copy().removeNote }}</p>
    </ConfirmDialog>
  </div>
</template>

<style scoped>
.view-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; min-height: 30px; }
.view-name { display: inline-flex; align-items: baseline; gap: 6px; min-width: 0; margin-right: auto; }
.view-name small { color: var(--color-muted); font-size: var(--text-xs); }
.view-name strong { overflow: hidden; color: var(--color-heading); font-size: var(--text-sm); font-weight: 600; text-overflow: ellipsis; white-space: nowrap; }
.view-save { gap: 6px; margin-left: auto; }
.view-dialog { width: min(420px, calc(100vw - 32px)); padding: 0; border: 1px solid var(--color-line); border-radius: var(--radius-lg); background: var(--color-card); color: var(--color-ink); box-shadow: var(--shadow-float); }
.view-dialog::backdrop { background: rgba(15, 23, 42, .35); }
.view-dialog form { display: grid; gap: 12px; padding: 18px; }
.view-dialog h2 { margin: 0; color: var(--color-heading); font-size: var(--text-md); font-weight: 600; }
.view-field { display: grid; gap: 6px; }
.view-field span { color: var(--color-heading); font-size: var(--text-sm); font-weight: 600; }
.view-field input { box-sizing: border-box; width: 100%; min-height: 36px; padding: 0 12px; border: 1px solid var(--color-control-line); border-radius: var(--radius-md); background: var(--color-control); color: var(--color-ink); font: inherit; font-size: var(--text-base); }
.view-actions { display: flex; justify-content: flex-end; gap: 8px; }
</style>
