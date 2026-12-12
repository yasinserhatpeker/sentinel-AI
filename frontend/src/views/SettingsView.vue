<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";

import ConfirmDialog from "../components/dashboard/ConfirmDialog.vue";
import SegmentedTabs from "../components/dashboard/SegmentedTabs.vue";
import SsoSettingsCard from "../components/settings/SsoSettingsCard.vue";
import LoadingSkeleton from "../components/shared/LoadingSkeleton.vue";
import RowMenu from "../components/dashboard/RowMenu.vue";
import StatusPill from "../components/dashboard/StatusPill.vue";
import SelectMenu from "../components/shared/SelectMenu.vue";
import { usePublicPreferences, type PublicTheme } from "../composables/public-preferences";
import { defineCopy, intlLocale, locale, setLocale, type Locale } from "../i18n";
import { deliveryLine, notificationCopy, notificationError } from "../notifications/labels";
import { createChannel, deleteChannel, getChannels, getPreference, savePreference, testChannel, updateChannel } from "../notifications/service";
import { NOTIFICATION_EVENTS, type ChannelKind, type NotificationChannel, type NotificationEvent, type NotificationSeverity } from "../notifications/types";
import { useSessionStore } from "../stores/session";
import { useToastStore } from "../stores/toast";
import { useWorkspaceStore } from "../stores/workspace";
import { TelemetryApiError } from "../telemetry/types";

const words = defineCopy({
  tr: {
    sections: "Ayar bölümleri", sso: "Kurumsal giriş (SSO)", actions: (name: string) => `${name} için işlemler`,
    mine: "Bildirimlerim", mineNote: "Bu projede Bildirimler sayfanıza hangi olayların düşeceği. Yalnızca sizi etkiler.",
    inApp: "Uygulama içi bildirimleri al", events: "Olaylar", from: "Hangi şiddetten itibaren", save: "Kaydet", saved: "Bildirim ayarlarınız kaydedildi.",
    channels: "Bildirim kanalları", channelsNote: "Olaylar bu kanallara da mesaj olarak gider. Mesajda yalnızca proje adı, servisler, şiddet, zaman ve olayın bağlantısı bulunur.",
    channelsReadOnly: "Kanalları proje sahibi ve yöneticiler düzenleyebilir.", none: "Henüz kanal eklenmedi.",
    add: "Kanal ekle", edit: "Kanalı düzenle", kind: "Uygulama", name: "Kanal adı", namePlaceholder: "Örneğin #operasyon",
    url: "Webhook adresi", urlEdit: "Yeni webhook adresi (boş bırakırsanız aynı kalır)",
    urlHelp: { slack: "Slack'te Incoming Webhooks ile oluşturduğunuz adres (https://hooks.slack.com/…).", teams: "Teams'te kanalın Workflows menüsünden \"webhook isteği alındığında kanala gönder\" akışıyla oluşturduğunuz adres." } as Record<ChannelKind, string>,
    language: "Mesaj dili", create: "Kanalı ekle", update: "Değişiklikleri kaydet", cancel: "Vazgeç",
    created: "Kanal eklendi. Bir test mesajı gönderip deneyebilirsiniz.", updated: "Kanal güncellendi.",
    test: "Test mesajı gönder", testSent: "Test mesajı gönderildi.", testFailed: (code: string) => `Test mesajı gönderilemedi (${code}).`,
    on: "Açık", off: "Kapalı", turnOn: "Aç", turnOff: "Kapat", remove: "Sil", editAction: "Düzenle",
    removeTitle: "Kanal silinsin mi?", removeBody: (name: string) => `${name} kanalına artık mesaj gönderilmeyecek. Bu işlem geri alınamaz.`, removed: "Kanal silindi.",
    appearance: "Görünüm", appearanceNote: "Yalnızca bu tarayıcıda geçerlidir ve üst çubuktaki seçeneklerle aynıdır.",
    theme: "Tema", light: "Açık", dark: "Koyu", languageLabel: "Dil",
    // Each language keeps its own name in both interfaces.
    languages: { tr: "Türkçe", en: "English" },
    failed: "Ayarlar yüklenemedi. Sayfayı yenileyin.",
  },
  en: {
    sections: "Settings sections", sso: "Single sign-on (SSO)", actions: (name: string) => `Actions for ${name}`,
    mine: "My notifications", mineNote: "Which incidents reach your Notifications page in this project. Only affects you.",
    inApp: "Get in-app notifications", events: "Events", from: "From which severity", save: "Save", saved: "Your notification settings are saved.",
    channels: "Notification channels", channelsNote: "Incidents are also posted to these channels. A message holds only the project name, services, severity, times and a link to the incident.",
    channelsReadOnly: "Project owners and admins can edit channels.", none: "No channels yet.",
    add: "Add a channel", edit: "Edit channel", kind: "App", name: "Channel name", namePlaceholder: "For example #ops",
    url: "Webhook address", urlEdit: "New webhook address (leave empty to keep the current one)",
    urlHelp: { slack: "The address you created with Incoming Webhooks in Slack (https://hooks.slack.com/…).", teams: "The address from the channel's Workflows menu, using \"post to a channel when a webhook request is received\"." } as Record<ChannelKind, string>,
    language: "Message language", create: "Add channel", update: "Save changes", cancel: "Cancel",
    created: "Channel added. Send a test message to try it.", updated: "Channel updated.",
    test: "Send test message", testSent: "Test message sent.", testFailed: (code: string) => `Test message failed (${code}).`,
    on: "On", off: "Off", turnOn: "Turn on", turnOff: "Turn off", remove: "Delete", editAction: "Edit",
    removeTitle: "Delete this channel?", removeBody: (name: string) => `${name} will no longer get messages. This can't be undone.`, removed: "Channel deleted.",
    appearance: "Appearance", appearanceNote: "Applies in this browser only and matches the choices in the top bar.",
    theme: "Theme", light: "Light", dark: "Dark", languageLabel: "Language",
    languages: { tr: "Türkçe", en: "English" },
    failed: "Couldn't load settings. Refresh the page.",
  },
});

const session = useSessionStore();
const workspace = useWorkspaceStore();
const toasts = useToastStore();
const { theme } = usePublicPreferences();
const canManage = computed(() => workspace.can("notifications.manage"));

const loading = ref(true);
const failed = ref(false);
const preference = reactive({ in_app_enabled: true, events: [...NOTIFICATION_EVENTS] as NotificationEvent[], min_severity: "warning" as NotificationSeverity });
const savingPreference = ref(false);
const channels = ref<NotificationChannel[]>([]);
const busy = ref("");
const removing = ref<NotificationChannel | null>(null);

const emptyForm = () => ({ id: "", kind: "slack" as ChannelKind, name: "", url: "", events: [...NOTIFICATION_EVENTS] as NotificationEvent[], min_severity: "warning" as NotificationSeverity, language: (locale.value === "en" ? "en" : "tr") as "tr" | "en" });
const form = reactive(emptyForm());
const formOpen = ref(false);
const formError = ref("");

const severityOptions = computed(() => (["warning", "critical"] as const).map((value) => ({ value, label: notificationCopy().severities[value]! })));
const kindOptions = computed(() => (["slack", "teams"] as const).map((value) => ({ value, label: notificationCopy().kinds[value]! })));
const languageOptions = computed(() => (["tr", "en"] as const).map((value) => ({ value, label: words().languages[value] })));
const themeTabs = computed(() => [{ value: "light" as PublicTheme, label: words().light }, { value: "dark" as PublicTheme, label: words().dark }]);
const localeTabs = computed(() => (["tr", "en"] as Locale[]).map((value) => ({ value, label: words().languages[value as "tr" | "en"] })));

function when(value: string) {
  return new Intl.DateTimeFormat(intlLocale(), { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}

function code(error: unknown) {
  return error instanceof TelemetryApiError ? error.code : "request_failed";
}

function eventsLine(events: NotificationEvent[]) {
  return events.map((event) => notificationCopy().events[event]).join(", ");
}

async function load() {
  loading.value = true;
  failed.value = false;
  try {
    const [mine, listed] = await Promise.all([
      session.withFreshAccess((token) => getPreference(token)),
      session.withFreshAccess((token) => getChannels(token)),
    ]);
    Object.assign(preference, mine);
    channels.value = listed.results;
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
}

async function saveMine() {
  savingPreference.value = true;
  try {
    Object.assign(preference, await session.withFreshAccess((token) => savePreference(token, { ...preference, events: [...preference.events] })));
    toasts.success(words().saved);
  } catch (error) {
    toasts.error(notificationError(code(error)));
  } finally {
    savingPreference.value = false;
  }
}

function startAdd() {
  Object.assign(form, emptyForm());
  formError.value = "";
  formOpen.value = true;
}

function startEdit(channel: NotificationChannel) {
  Object.assign(form, { id: channel.id, kind: channel.kind, name: channel.name, url: "", events: [...channel.events], min_severity: channel.min_severity, language: channel.language });
  formError.value = "";
  formOpen.value = true;
}

async function submit() {
  formError.value = "";
  busy.value = "form";
  const input = { name: form.name, events: [...form.events], min_severity: form.min_severity, language: form.language, ...(form.url ? { url: form.url } : {}) };
  try {
    if (form.id) {
      const saved = await session.withFreshAccess((token) => updateChannel(token, form.id, input));
      channels.value = channels.value.map((item) => (item.id === saved.id ? saved : item));
      toasts.success(words().updated);
    } else {
      const saved = await session.withFreshAccess((token) => createChannel(token, { ...input, kind: form.kind }));
      channels.value = [...channels.value, saved];
      toasts.success(words().created);
    }
    form.url = "";
    formOpen.value = false;
  } catch (error) {
    formError.value = notificationError(code(error));
  } finally {
    busy.value = "";
  }
}

async function toggle(channel: NotificationChannel) {
  busy.value = channel.id;
  try {
    const saved = await session.withFreshAccess((token) => updateChannel(token, channel.id, { enabled: !channel.enabled }));
    channels.value = channels.value.map((item) => (item.id === saved.id ? saved : item));
  } catch (error) {
    toasts.error(notificationError(code(error)));
  } finally {
    busy.value = "";
  }
}

async function sendTest(channel: NotificationChannel) {
  busy.value = channel.id;
  try {
    const result = await session.withFreshAccess((token) => testChannel(token, channel.id));
    if (result.status === "sent") toasts.success(words().testSent);
    else toasts.error(notificationCopy().errors[result.error_code] ?? words().testFailed(result.error_code));
  } catch (error) {
    toasts.error(notificationError(code(error)));
  } finally {
    busy.value = "";
  }
}

async function removeConfirmed() {
  const channel = removing.value;
  removing.value = null;
  if (!channel) return;
  try {
    await session.withFreshAccess((token) => deleteChannel(token, channel.id));
    channels.value = channels.value.filter((item) => item.id !== channel.id);
    toasts.success(words().removed);
  } catch (error) {
    toasts.error(notificationError(code(error)));
  }
}

onMounted(load);
</script>

<template>
  <nav class="settings-toc" :aria-label="words().sections">
    <a href="#channels-title">{{ words().channels }}</a>
    <a href="#sso-title">{{ words().sso }}</a>
    <a href="#mine-title">{{ words().mine }}</a>
    <a href="#appearance-title">{{ words().appearance }}</a>
  </nav>
  <p v-if="failed" class="dash-notice dash-notice--error" role="alert">{{ words().failed }}</p>
  <div class="settings-stack">
      <section class="settings-card" aria-labelledby="channels-title">
        <div class="dash-section-head">
          <h2 id="channels-title">{{ words().channels }}</h2>
          <button v-if="canManage && !formOpen" type="button" class="dash-btn dash-btn--secondary dash-btn--sm" @click="startAdd">{{ words().add }}</button>
        </div>
        <p class="settings-note">{{ words().channelsNote }}</p>
        <p v-if="!canManage" class="settings-note">{{ words().channelsReadOnly }}</p>

        <form v-if="formOpen" class="settings-form" @submit.prevent="submit">
          <h3>{{ form.id ? words().edit : words().add }}</h3>
          <div v-if="!form.id" class="settings-field">
            <span id="channel-kind">{{ words().kind }}</span>
            <SelectMenu v-model="form.kind" :options="kindOptions" labelledby="channel-kind" />
          </div>
          <label class="settings-field">
            <span>{{ words().name }}</span>
            <input v-model="form.name" type="text" maxlength="64" required :placeholder="words().namePlaceholder" />
          </label>
          <label class="settings-field">
            <span>{{ form.id ? words().urlEdit : words().url }}</span>
            <input v-model="form.url" type="password" autocomplete="off" spellcheck="false" :required="!form.id" maxlength="2048" />
            <small>{{ words().urlHelp[form.kind] }}</small>
          </label>
          <fieldset class="settings-field">
            <legend>{{ words().events }}</legend>
            <label v-for="event in NOTIFICATION_EVENTS" :key="event" class="settings-check">
              <input v-model="form.events" type="checkbox" :value="event" /> {{ notificationCopy().events[event] }}
            </label>
          </fieldset>
          <div class="settings-row">
            <div class="settings-field">
              <span id="channel-severity">{{ words().from }}</span>
              <SelectMenu v-model="form.min_severity" :options="severityOptions" labelledby="channel-severity" />
            </div>
            <div class="settings-field">
              <span id="channel-language">{{ words().language }}</span>
              <SelectMenu v-model="form.language" :options="languageOptions" labelledby="channel-language" />
            </div>
          </div>
          <p v-if="formError" class="settings-error" role="alert">{{ formError }}</p>
          <div class="settings-actions">
            <button type="submit" class="dash-btn" :disabled="busy === 'form' || !form.events.length">{{ form.id ? words().update : words().create }}</button>
            <button type="button" class="dash-btn dash-btn--quiet" @click="formOpen = false">{{ words().cancel }}</button>
          </div>
        </form>

        <LoadingSkeleton v-if="loading" variant="records" :lines="2" />
        <ul v-else-if="channels.length" class="settings-list">
          <li v-for="channel in channels" :key="channel.id">
            <div>
              <strong>{{ channel.name }} <StatusPill :tone="channel.enabled ? 'green' : 'grey'" :label="channel.enabled ? words().on : words().off" /></strong>
              <span>{{ notificationCopy().kinds[channel.kind] }} · {{ channel.url_hint }}</span>
              <span>{{ eventsLine(channel.events) }} · {{ notificationCopy().severities[channel.min_severity] }}</span>
              <span :class="{ 'settings-failed': channel.last_delivery?.status === 'failed' }">{{ deliveryLine(channel, when) }}</span>
            </div>
            <RowMenu v-if="canManage" :label="words().actions(channel.name)">
              <button type="button" class="dash-menu-item" :disabled="busy === channel.id || !channel.enabled" @click="sendTest(channel)">{{ words().test }}</button>
              <button type="button" class="dash-menu-item" :disabled="busy === channel.id" @click="startEdit(channel)">{{ words().editAction }}</button>
              <button type="button" class="dash-menu-item" :disabled="busy === channel.id" @click="toggle(channel)">{{ channel.enabled ? words().turnOff : words().turnOn }}</button>
              <button type="button" class="dash-menu-item settings-danger" @click="removing = channel">{{ words().remove }}</button>
            </RowMenu>
          </li>
        </ul>
        <p v-else class="settings-note">{{ words().none }}</p>
      </section>

      <SsoSettingsCard />

      <section class="settings-card" aria-labelledby="mine-title">
        <h2 id="mine-title">{{ words().mine }}</h2>
        <p class="settings-note">{{ words().mineNote }}</p>
        <LoadingSkeleton v-if="loading" variant="records" :lines="3" />
        <form v-else class="settings-form settings-form--plain" @submit.prevent="saveMine">
          <label class="settings-check"><input v-model="preference.in_app_enabled" type="checkbox" /> {{ words().inApp }}</label>
          <fieldset class="settings-field" :disabled="!preference.in_app_enabled">
            <legend>{{ words().events }}</legend>
            <label v-for="event in NOTIFICATION_EVENTS" :key="event" class="settings-check">
              <input v-model="preference.events" type="checkbox" :value="event" /> {{ notificationCopy().events[event] }}
            </label>
          </fieldset>
          <div class="settings-field">
            <span id="mine-severity">{{ words().from }}</span>
            <SelectMenu v-model="preference.min_severity" :options="severityOptions" labelledby="mine-severity" />
          </div>
          <div class="settings-actions">
            <button type="submit" class="dash-btn" :disabled="savingPreference || !preference.events.length">{{ words().save }}</button>
          </div>
        </form>
      </section>

      <section class="settings-card" aria-labelledby="appearance-title">
        <h2 id="appearance-title">{{ words().appearance }}</h2>
        <p class="settings-note">{{ words().appearanceNote }}</p>
        <div class="settings-field">
          <span>{{ words().theme }}</span>
          <SegmentedTabs v-model="theme" :options="themeTabs" :label="words().theme" />
        </div>
        <div class="settings-field">
          <span>{{ words().languageLabel }}</span>
          <SegmentedTabs :model-value="locale" :options="localeTabs" :label="words().languageLabel" @update:model-value="setLocale" />
        </div>
      </section>
  </div>

  <ConfirmDialog :open="Boolean(removing)" :title="words().removeTitle" :confirm-label="words().remove" @confirm="removeConfirmed" @cancel="removing = null">
    {{ removing ? words().removeBody(removing.name) : "" }}
  </ConfirmDialog>
</template>

<!-- Not scoped: the settings-* classes are shared with the cards under components/settings. -->
<style>
/* One column of sections with a short section list on top (spec dashboard-ui-refresh → Ayarlar). */
.settings-toc { display: flex; flex-wrap: wrap; gap: 4px 18px; padding-bottom: 4px; }
.settings-toc a { color: var(--color-link); font-size: var(--text-base); font-weight: 600; text-decoration: none; }
@media (hover: hover) { .settings-toc a:hover { text-decoration: underline; } }
.settings-stack { display: grid; gap: 20px; max-width: 880px; }
.settings-card { display: flex; flex-direction: column; gap: 14px; padding: 20px; border: 1px solid var(--color-line); border-radius: var(--radius-lg); background: var(--color-card); scroll-margin-top: 16px; }
.settings-card h2 { margin: 0; color: var(--color-heading); font-size: var(--text-md); font-weight: 600; scroll-margin-top: 16px; }
.settings-note { margin: 0; color: var(--color-muted); font-size: var(--text-base); line-height: 1.6; }
.settings-error { margin: 0; color: var(--tint-red-ink); font-size: var(--text-base); }
.settings-small { min-height: 30px; padding: 0 10px; font-size: var(--text-sm); }
.settings-form { display: grid; gap: 14px; padding: 16px; border: 1px solid var(--color-line); border-radius: var(--radius-lg); background: var(--color-surface); }
.settings-form--plain { padding: 0; border: 0; background: none; }
.settings-form h3 { margin: 0; color: var(--color-heading); font-size: var(--text-base); font-weight: 600; }
.settings-field { display: grid; gap: 6px; margin: 0; padding: 0; border: 0; min-width: 0; }
.settings-field > span, .settings-field legend { color: var(--color-heading); font-size: var(--text-base); font-weight: 600; }
.settings-field legend { margin-bottom: 6px; }
.settings-field input[type="text"], .settings-field input[type="password"], .settings-field input[type="url"] { min-height: 36px; padding: 0 12px; border: 1px solid var(--color-control-line); border-radius: var(--radius-md); background: var(--color-control); color: var(--color-ink); font: inherit; font-size: var(--text-base); }
.settings-field small { color: var(--color-muted); font-size: var(--text-sm); line-height: 1.5; }
.settings-field:disabled { opacity: .55; }
.settings-check { display: flex; align-items: center; gap: 8px; color: var(--color-ink); font-size: var(--text-base); cursor: pointer; }
.settings-check input { width: 16px; height: 16px; accent-color: var(--select-mark); }
.settings-row { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.settings-actions { display: flex; flex-wrap: wrap; gap: 10px; }
.settings-list { display: grid; margin: 0; padding: 0; border-top: 1px solid var(--color-line); list-style: none; }
.settings-list li { display: flex; align-items: center; gap: 12px; padding: 12px 2px; border-bottom: 1px solid var(--color-line); }
.settings-list li > div:first-child { display: grid; flex: 1 1 14rem; gap: 3px; min-width: 0; }
.settings-list strong { display: flex; align-items: center; gap: 8px; color: var(--color-heading); font-size: var(--text-base); font-weight: 600; overflow-wrap: anywhere; }
.settings-list span:not(.dash-pill) { color: var(--color-muted); font-size: var(--text-sm); overflow-wrap: anywhere; }
.settings-list .settings-failed { color: var(--tint-red-ink); }
.settings-buttons { display: flex; flex-wrap: wrap; gap: 8px; }
.settings-danger { color: var(--tint-red-ink); }
.settings-pill { padding: 2px 8px; border-radius: var(--radius-sm); background: var(--color-surface-alt); color: var(--color-heading) !important; font-size: var(--text-xs); font-weight: 600; }
.settings-pill--off { color: var(--color-muted) !important; }
@media (max-width: 900px) { .settings-row { grid-template-columns: 1fr; } }
</style>
