<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";

import SegmentedTabs from "../components/dashboard/SegmentedTabs.vue";
import LoadingSkeleton from "../components/shared/LoadingSkeleton.vue";
import { usePublicPreferences } from "../composables/public-preferences";
import { defineCopy, type Locale } from "../i18n";
import { roleCopy } from "../workspace/team";
import type { MemberRole } from "../workspace/types";
import { usePeopleStore } from "../stores/people";
import { useToastStore } from "../stores/toast";
import { useWorkspaceStore } from "../stores/workspace";

/* The person's own profile (spec dashboard-saved-views-and-ownership, AC5–AC6). */
const copy = defineCopy({
  tr: {
    title: "Profil", name: "Adınız", nameNote: "Ekip ve olay sahibi listelerinde bu ad görünür.", email: "E-posta", role: "Bu projedeki rolünüz",
    language: "Dil", theme: "Tema", light: "Açık", dark: "Koyu", save: "Adı kaydet", saving: "Kaydediliyor", saved: "Profil güncellendi.",
    failed: "Profil kaydedilemedi, yeniden deneyin.", loadFailed: "Profil yüklenemedi. Sayfayı yenileyin.",
    prefsNote: "Dil ve tema hesabınıza kaydedilir; başka bir tarayıcıda oturum açtığınızda da aynı görünür.",
  },
  en: {
    title: "Profile", name: "Your name", nameNote: "This name shows in the team and incident owner lists.", email: "Email", role: "Your role in this project",
    language: "Language", theme: "Theme", light: "Light", dark: "Dark", save: "Save name", saving: "Saving", saved: "Profile updated.",
    failed: "Couldn't save the profile, try again.", loadFailed: "Couldn't load the profile. Refresh the page.",
    prefsNote: "Language and theme are saved to your account, so another browser looks the same after you sign in.",
  },
});

const people = usePeopleStore();
const workspace = useWorkspaceStore();
const preferences = usePublicPreferences();
const toasts = useToastStore();
const loading = ref(!people.profile);
const name = ref(people.profile?.name ?? "");
const saving = ref(false);
watch(() => people.profile?.name, (value) => { if (value !== undefined) name.value = value; });

// Each language is named in itself, the same in both languages.
const names = {
  languages: { tr: "Türkçe", en: "English" },
};
const languages = (["tr", "en"] as Locale[]).map((value) => ({ value, label: names.languages[value] }));
const themes = computed(() => [{ value: "light" as const, label: copy().light }, { value: "dark" as const, label: copy().dark }]);
const roleLabel = computed(() => roleCopy().names[workspace.current?.role as MemberRole] ?? "");
const changed = computed(() => Boolean(people.profile) && name.value.trim() !== "" && name.value.trim() !== people.profile?.name);

async function saveName() {
  saving.value = true;
  try {
    await people.saveProfileChange({ name: name.value.trim() });
    toasts.success(copy().saved);
  } catch {
    toasts.error(copy().failed);
  } finally {
    saving.value = false;
  }
}

onMounted(async () => {
  if (!people.profile) await people.loadProfile();
  loading.value = false;
});
</script>

<template>
  <LoadingSkeleton v-if="loading" variant="lines" :lines="4" />
  <p v-else-if="!people.profile" class="dash-notice dash-notice--error" role="alert">{{ copy().loadFailed }}</p>
  <div v-else class="profile">
    <form class="dash-panel profile-card" @submit.prevent="saveName">
      <label class="profile-field">
        <span>{{ copy().name }}</span>
        <input v-model="name" type="text" maxlength="150" required autocomplete="name" />
        <small>{{ copy().nameNote }}</small>
      </label>
      <dl class="profile-facts">
        <div><dt>{{ copy().email }}</dt><dd>{{ people.profile.email || people.profile.username }}</dd></div>
        <div v-if="roleLabel"><dt>{{ copy().role }}</dt><dd>{{ roleLabel }}</dd></div>
      </dl>
      <div><button type="submit" class="dash-btn" :disabled="!changed || saving">{{ saving ? copy().saving : copy().save }}</button></div>
    </form>
    <section class="dash-panel profile-card" :aria-label="`${copy().language}, ${copy().theme}`">
      <div class="profile-field">
        <span id="profile-language">{{ copy().language }}</span>
        <SegmentedTabs v-model="preferences.locale.value" :options="languages" :label="copy().language" />
      </div>
      <div class="profile-field">
        <span id="profile-theme">{{ copy().theme }}</span>
        <SegmentedTabs v-model="preferences.theme.value" :options="themes" :label="copy().theme" />
      </div>
      <p class="dash-note">{{ copy().prefsNote }}</p>
    </section>
  </div>
</template>

<style scoped>
.profile { display: grid; gap: 16px; max-width: 640px; }
.profile-card { gap: 18px; }
.profile-field { display: grid; justify-items: start; gap: 6px; }
.profile-field > span { color: var(--color-heading); font-size: var(--text-base); font-weight: 600; }
.profile-field input { box-sizing: border-box; width: 100%; min-height: 36px; padding: 0 12px; border: 1px solid var(--color-control-line); border-radius: var(--radius-md); background: var(--color-control); color: var(--color-ink); font: inherit; font-size: var(--text-base); }
.profile-field small { color: var(--color-muted); font-size: var(--text-sm); }
.profile-facts { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; margin: 0; padding: 0; border: 0; }
.profile-facts div { display: grid; gap: 2px; }
.profile-facts dt { color: var(--color-muted); font-size: var(--text-sm); }
.profile-facts dd { margin: 0; color: var(--color-ink); font-size: var(--text-base); overflow-wrap: anywhere; }
@media (max-width: 560px) { .profile-facts { grid-template-columns: 1fr; } }
</style>
