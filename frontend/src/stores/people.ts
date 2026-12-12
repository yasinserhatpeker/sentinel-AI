import { defineStore } from "pinia";
import { ref, watch } from "vue";

import { usePublicPreferences } from "../composables/public-preferences";
import { createView, deleteView, getOwnerCandidates, getProfile, getViews, saveProfile, updateView, type OwnerCandidate, type Profile, type SavedView, type SavedViewFilter } from "../people/service";
import { useSessionStore } from "./session";

/* Saved views, owner candidates and the profile (spec dashboard-saved-views-and-ownership). */
export const usePeopleStore = defineStore("people", () => {
  const session = useSessionStore();
  const preferences = usePublicPreferences();
  const profile = ref<Profile | null>(null);
  const views = ref<SavedView[]>([]);
  const candidates = ref<OwnerCandidate[]>([]);
  let syncing = false;

  /** Loads the profile and applies its language and theme, so a new browser looks the same. */
  async function loadProfile() {
    try {
      profile.value = await session.withFreshAccess(getProfile);
      syncing = true;
      preferences.locale.value = profile.value.language;
      preferences.theme.value = profile.value.theme;
      syncing = false;
    } catch {
      profile.value = null;
    }
  }
  // The top bar switches save back to the profile, so the choice follows the person.
  watch([preferences.locale, preferences.theme], ([language, theme]) => {
    if (syncing || !profile.value || (profile.value.language === language && profile.value.theme === theme)) return;
    void saveProfileChange({ language, theme }).catch(() => undefined);
  });
  async function saveProfileChange(change: Partial<Pick<Profile, "name" | "language" | "theme">>) {
    profile.value = await session.withFreshAccess((token) => saveProfile(token, change));
    return profile.value;
  }

  async function loadViews() {
    try { views.value = (await session.withFreshAccess(getViews)).results; } catch { views.value = []; }
  }
  async function saveView(name: string, filter: SavedViewFilter, id?: string) {
    const saved = (await session.withFreshAccess((token) => (id ? updateView(token, id, name, filter) : createView(token, name, filter)))).view;
    views.value = id ? views.value.map((item) => (item.id === id ? saved : item)) : [...views.value, saved];
    return saved;
  }
  async function removeView(id: string) {
    await session.withFreshAccess((token) => deleteView(token, id));
    views.value = views.value.filter((item) => item.id !== id);
  }

  async function loadCandidates() {
    try { candidates.value = (await session.withFreshAccess(getOwnerCandidates)).results; } catch { candidates.value = []; }
  }

  function reset() { profile.value = null; views.value = []; candidates.value = []; }

  return { profile, views, candidates, loadProfile, saveProfileChange, loadViews, saveView, removeView, loadCandidates, reset };
});
