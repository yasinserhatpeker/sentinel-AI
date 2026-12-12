<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";

import ConfirmDialog from "../dashboard/ConfirmDialog.vue";
import LoadingSkeleton from "../shared/LoadingSkeleton.vue";
import SelectMenu from "../shared/SelectMenu.vue";
import { defineCopy } from "../../i18n";
import { ssoMessage } from "../../sso/labels";
import { getSso, removeSso, saveSso, startLink, type GroupRole, type SsoRole, type SsoSettings } from "../../sso/service";
import { useSessionStore } from "../../stores/session";
import { useToastStore } from "../../stores/toast";
import { useWorkspaceStore } from "../../stores/workspace";
import { TelemetryApiError } from "../../telemetry/types";
import { roleCopy } from "../../workspace/team";

const words = defineCopy({
  tr: {
    title: "Kurumsal giriş (SSO)",
    note: "Ekibiniz şirket hesabıyla (Microsoft Entra ID, Okta, Google Workspace…) giriş yapar. Şirketinizde kapatılan bir hesap en geç 8 saat içinde dışarıda kalır.",
    stateOff: "Bu projede kurumsal giriş kapalı.", stateOn: "Bu projede kurumsal giriş açık.", stateRequired: "Bu projeye yalnızca kurumsal girişle girilebilir.",
    planNote: "Kurumsal giriş Enterprise planında kullanılabilir.", ownerNote: "Kurumsal girişi proje sahibi ayarlar.",
    redirect: "Yönlendirme adresi", redirectHelp: "Bu adresi kimlik sağlayıcınızdaki uygulama kaydına \"redirect URI\" olarak ekleyin.", copy: "Kopyala", copied: "Adres kopyalandı.",
    issuer: "Sağlayıcı adresi (issuer)", issuerHelp: "Örneğin https://login.microsoftonline.com/<kiracı>/v2.0",
    clientId: "İstemci kimliği (client ID)", secret: "İstemci gizli anahtarı (client secret)", secretKeep: "Yeni gizli anahtar (boş bırakırsanız aynı kalır)",
    defaultRole: "Yeni gelenlerin rolü", groupClaim: "Grup alanı", groupClaimHelp: "Sağlayıcının grupları gönderdiği alan, çoğunlukla \"groups\". Google Workspace grup göndermez.",
    groups: "Grup eşlemeleri", groupName: "Grup adı ya da kimliği", groupRole: "Bu grubun rolü", addGroup: "Eşleme ekle", removeGroup: "Kaldır",
    onlyMapped: "Yalnızca eşlenen gruplardaki kişiler girebilsin", requireSso: "Bu projeye yalnızca kurumsal girişle girilebilsin",
    requireHelp: "Açtığınızda siz acil durumlar için parolanızla girmeye devam edersiniz.",
    save: "Kaydet", saved: "Kurumsal giriş ayarları kaydedildi.", remove: "Kurumsal girişi kaldır",
    removeTitle: "Kurumsal giriş kaldırılsın mı?", removeBody: "Kurumsal girişle açılmış oturumlar bir sonraki yenilemede kapanır. Hesaplar ve üyelikler olduğu gibi kalır.", removed: "Kurumsal giriş kaldırıldı.",
    link: "Şirket hesabımı bağla", linkHelp: "Parolayla açtığınız hesabı şirket hesabınıza bağlarsanız kurumsal girişle de girebilirsiniz.", linked: "Şirket hesabınız bağlandı.",
    failed: "Kurumsal giriş ayarları yüklenemedi.",
  },
  en: {
    title: "Company sign-in (SSO)",
    note: "Your team signs in with their company account (Microsoft Entra ID, Okta, Google Workspace…). An account closed at your company is out within 8 hours.",
    stateOff: "Company sign-in is off for this project.", stateOn: "Company sign-in is on for this project.", stateRequired: "This project can only be opened with company sign-in.",
    planNote: "Company sign-in is available on the Enterprise plan.", ownerNote: "The project owner sets up company sign-in.",
    redirect: "Redirect address", redirectHelp: "Add this address to the app registration at your identity provider as the redirect URI.", copy: "Copy", copied: "Address copied.",
    issuer: "Provider address (issuer)", issuerHelp: "For example https://login.microsoftonline.com/<tenant>/v2.0",
    clientId: "Client ID", secret: "Client secret", secretKeep: "New client secret (leave empty to keep the current one)",
    defaultRole: "Role for new people", groupClaim: "Group field", groupClaimHelp: "The field the provider sends groups in, usually \"groups\". Google Workspace sends no groups.",
    groups: "Group mappings", groupName: "Group name or ID", groupRole: "Role for this group", addGroup: "Add mapping", removeGroup: "Remove",
    onlyMapped: "Only people in mapped groups may sign in", requireSso: "This project can only be opened with company sign-in",
    requireHelp: "When you turn this on, you keep password access for emergencies.",
    save: "Save", saved: "Company sign-in settings saved.", remove: "Remove company sign-in",
    removeTitle: "Remove company sign-in?", removeBody: "Sessions opened with company sign-in end at their next refresh. Accounts and memberships stay as they are.", removed: "Company sign-in removed.",
    link: "Link my company account", linkHelp: "Link the account you opened with a password to your company account, so you can also use company sign-in.", linked: "Your company account is linked.",
    failed: "Couldn't load the company sign-in settings.",
  },
});

const ROLES: SsoRole[] = ["viewer", "operator", "admin"];
const session = useSessionStore();
const workspace = useWorkspaceStore();
const toasts = useToastStore();
const route = useRoute();
const router = useRouter();

const isOwner = computed(() => workspace.can("sso.manage"));
const enterprise = computed(() => workspace.current?.plan === "enterprise");
const loading = ref(true);
const failed = ref(false);
const busy = ref(false);
const confirmRemove = ref(false);
const settings = ref<SsoSettings>({ enabled: false, require_sso: false });
const form = reactive({ issuer: "", client_id: "", client_secret: "", default_role: "viewer" as SsoRole, group_claim: "groups", group_roles: [] as GroupRole[], only_mapped_groups: false, require_sso: false });
const formError = ref("");
const roleOptions = computed(() => ROLES.map((value) => ({ value, label: roleCopy().names[value] })));

function code(error: unknown) {
  return error instanceof TelemetryApiError ? error.code : "request_failed";
}

function fill(value: SsoSettings) {
  settings.value = value;
  Object.assign(form, {
    issuer: value.issuer ?? "", client_id: value.client_id ?? "", client_secret: "", default_role: value.default_role ?? "viewer",
    group_claim: value.group_claim ?? "groups", group_roles: (value.group_roles ?? []).map((item) => ({ ...item })),
    only_mapped_groups: value.only_mapped_groups ?? false, require_sso: value.require_sso,
  });
}

async function load() {
  loading.value = true;
  failed.value = false;
  try {
    fill(await session.withFreshAccess((token) => getSso(token)));
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
}

async function save() {
  formError.value = "";
  busy.value = true;
  try {
    const { client_secret, ...rest } = form;
    const input = { ...rest, group_roles: form.group_roles.filter((item) => item.group.trim()), ...(client_secret ? { client_secret } : {}) };
    fill(await session.withFreshAccess((token) => saveSso(token, input)));
    toasts.success(words().saved);
  } catch (error) {
    formError.value = ssoMessage(code(error));
  } finally {
    busy.value = false;
  }
}

async function remove() {
  confirmRemove.value = false;
  busy.value = true;
  try {
    await session.withFreshAccess((token) => removeSso(token));
    fill({ enabled: false, require_sso: false, redirect_uri: settings.value.redirect_uri });
    toasts.success(words().removed);
  } catch (error) {
    toasts.error(ssoMessage(code(error)));
  } finally {
    busy.value = false;
  }
}

async function link() {
  busy.value = true;
  try {
    const { redirect } = await session.withFreshAccess((token) => startLink(token, workspace.current?.slug ?? ""));
    window.location.assign(redirect);
  } catch (error) {
    toasts.error(ssoMessage(code(error)));
    busy.value = false;
  }
}

async function copyRedirect() {
  if (!settings.value.redirect_uri) return;
  await navigator.clipboard?.writeText(settings.value.redirect_uri);
  toasts.success(words().copied);
}

onMounted(() => {
  void load();
  if (route.query.sso_linked === "1") {
    toasts.success(words().linked);
    void router.replace({ query: { ...route.query, sso_linked: undefined } });
  }
});
</script>

<template>
  <section class="settings-card" aria-labelledby="sso-title">
    <h2 id="sso-title">{{ words().title }}</h2>
    <p class="settings-note">{{ words().note }}</p>
    <LoadingSkeleton v-if="loading" variant="records" :lines="2" />
    <p v-else-if="failed" class="settings-error" role="alert">{{ words().failed }}</p>
    <template v-else>
      <p class="settings-note"><strong>{{ settings.require_sso ? words().stateRequired : settings.enabled ? words().stateOn : words().stateOff }}</strong></p>

      <div v-if="settings.enabled" class="settings-actions">
        <button type="button" class="dash-btn dash-btn--quiet settings-small" :disabled="busy" @click="link">{{ words().link }}</button>
        <small class="settings-note">{{ words().linkHelp }}</small>
      </div>

      <p v-if="!isOwner" class="settings-note">{{ words().ownerNote }}</p>
      <p v-else-if="!enterprise" class="settings-note">{{ words().planNote }}</p>
      <form v-else class="settings-form" @submit.prevent="save">
        <div class="settings-field">
          <span>{{ words().redirect }}</span>
          <div class="settings-copy"><code>{{ settings.redirect_uri }}</code><button type="button" class="dash-btn dash-btn--quiet settings-small" @click="copyRedirect">{{ words().copy }}</button></div>
          <small>{{ words().redirectHelp }}</small>
        </div>
        <label class="settings-field">
          <span>{{ words().issuer }}</span>
          <input v-model="form.issuer" type="text" inputmode="url" spellcheck="false" maxlength="512" required />
          <small>{{ words().issuerHelp }}</small>
        </label>
        <div class="settings-row">
          <label class="settings-field">
            <span>{{ words().clientId }}</span>
            <input v-model="form.client_id" type="text" spellcheck="false" maxlength="255" required />
          </label>
          <label class="settings-field">
            <span>{{ settings.has_secret ? words().secretKeep : words().secret }}</span>
            <input v-model="form.client_secret" type="password" autocomplete="off" spellcheck="false" maxlength="2048" :required="!settings.has_secret" />
          </label>
        </div>
        <div class="settings-row">
          <div class="settings-field">
            <span id="sso-default-role">{{ words().defaultRole }}</span>
            <SelectMenu v-model="form.default_role" :options="roleOptions" labelledby="sso-default-role" />
          </div>
          <label class="settings-field">
            <span>{{ words().groupClaim }}</span>
            <input v-model="form.group_claim" type="text" spellcheck="false" maxlength="64" />
          </label>
        </div>
        <small class="settings-note">{{ words().groupClaimHelp }}</small>
        <fieldset class="settings-field">
          <legend>{{ words().groups }}</legend>
          <div v-for="(item, index) in form.group_roles" :key="index" class="settings-row settings-group">
            <label class="settings-field"><span class="sr-only">{{ words().groupName }}</span><input v-model="item.group" type="text" spellcheck="false" maxlength="256" :placeholder="words().groupName" /></label>
            <div class="settings-group-role">
              <span :id="`sso-group-role-${index}`" class="sr-only">{{ words().groupRole }}</span>
              <SelectMenu v-model="item.role" :options="roleOptions" :labelledby="`sso-group-role-${index}`" />
              <button type="button" class="dash-btn dash-btn--quiet settings-small" @click="form.group_roles.splice(index, 1)">{{ words().removeGroup }}</button>
            </div>
          </div>
          <div><button type="button" class="dash-btn dash-btn--quiet settings-small" :disabled="form.group_roles.length >= 50" @click="form.group_roles.push({ group: '', role: 'viewer' })">{{ words().addGroup }}</button></div>
        </fieldset>
        <label class="settings-check"><input v-model="form.only_mapped_groups" type="checkbox" /> {{ words().onlyMapped }}</label>
        <label class="settings-check"><input v-model="form.require_sso" type="checkbox" /> {{ words().requireSso }}</label>
        <small class="settings-note">{{ words().requireHelp }}</small>
        <p v-if="formError" class="settings-error" role="alert">{{ formError }}</p>
        <div class="settings-actions">
          <button type="submit" class="dash-btn" :disabled="busy">{{ words().save }}</button>
          <button v-if="settings.enabled" type="button" class="dash-btn dash-btn--quiet" :disabled="busy" @click="confirmRemove = true">{{ words().remove }}</button>
        </div>
      </form>
    </template>
  </section>

  <ConfirmDialog :open="confirmRemove" :title="words().removeTitle" :confirm-label="words().remove" @confirm="remove" @cancel="confirmRemove = false">
    {{ words().removeBody }}
  </ConfirmDialog>
</template>

<style scoped>
.settings-copy { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.settings-copy code { padding: 6px 10px; border-radius: var(--radius-md); background: var(--color-card); color: var(--color-ink); font-size: var(--text-sm); overflow-wrap: anywhere; }
.settings-group { align-items: center; margin-bottom: 8px; }
.settings-group-role { display: flex; align-items: center; gap: 8px; }
</style>
