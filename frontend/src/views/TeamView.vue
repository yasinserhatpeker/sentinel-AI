<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import ConfirmDialog from "../components/dashboard/ConfirmDialog.vue";
import LoadingSkeleton from "../components/shared/LoadingSkeleton.vue";
import SelectMenu from "../components/shared/SelectMenu.vue";
import { defineCopy, intlLocale } from "../i18n";
import { useSessionStore } from "../stores/session";
import { useToastStore } from "../stores/toast";
import { useWorkspaceStore } from "../stores/workspace";
import { canEditMember, grantableRoles, invitationLink, roleCopy, teamMessage } from "../workspace/team";
import { changeMemberRole, getMembers, inviteMember, removeMember, revokeInvitation } from "../workspace/service";
import type { Invitation, Member, MemberRole } from "../workspace/types";
import { TelemetryApiError } from "../telemetry/types";

const words = defineCopy({
  tr: {
    intro: "Projeye kimlerin erişebildiğini ve ne yapabildiğini buradan yönetin.",
    members: "Ekip", count: (n: number) => `${n} kişi`, you: "siz",
    remove: "Çıkar",
    removeTitle: "Ekipten çıkarılsın mı?", removeConfirm: "Evet, çıkar",
    removeBody: (name: string) => `${name} bu projeye bir daha giremez. İsterseniz sonra yeniden davet edebilirsiniz.`,
    removed: (name: string) => `${name} ekipten çıkarıldı.`, changed: (name: string) => `${name} kişisinin rolü güncellendi.`,
    invite: "Davet et", inviteNote: "Bağlantı bir kez gösterilir, 7 gün geçerlidir ve tek kişi kullanabilir. Kopyalayıp davet ettiğiniz kişiye iletin.",
    role: "Rol", creating: "Oluşturuluyor", create: "Davet bağlantısı oluştur",
    ready: "Davet bağlantısı hazır.", readyNote: "Şimdi kopyalayın, bu bağlantı bir daha gösterilmez.",
    copy: "Kopyala", copied: "Kopyalandı", hide: "Kopyaladım, gizle", copyFailed: "Kopyalanamadı. Metni seçip elle kopyalayın.",
    open: "Bekleyen davetler", until: (when: string) => `${when} tarihine kadar geçerli`, cancel: "İptal et", cancelled: "Davet iptal edildi.",
    noInvites: "Bekleyen davet yok.", loadFailed: "Ekip yüklenemedi. Sayfayı yenileyin.",
  },
  en: {
    intro: "Manage who can open this project and what they can do.",
    members: "Team", count: (n: number) => (n === 1 ? "1 person" : `${n} people`), you: "you",
    remove: "Remove",
    removeTitle: "Remove from the team?", removeConfirm: "Yes, remove",
    removeBody: (name: string) => `${name} won't be able to open this project any more. You can invite them again later.`,
    removed: (name: string) => `${name} was removed from the team.`, changed: (name: string) => `${name}'s role was updated.`,
    invite: "Invite", inviteNote: "The link is shown once, works for 7 days and can be used by one person. Copy it and send it to the person you're inviting.",
    role: "Role", creating: "Creating", create: "Create invitation link",
    ready: "Your invitation link is ready.", readyNote: "Copy it now, it won't be shown again.",
    copy: "Copy", copied: "Copied", hide: "I've copied it, hide", copyFailed: "Couldn't copy. Select the text and copy it by hand.",
    open: "Pending invitations", until: (when: string) => `Valid until ${when}`, cancel: "Cancel", cancelled: "Invitation cancelled.",
    noInvites: "No pending invitations.", loadFailed: "Couldn't load the team. Refresh the page.",
  },
});

const session = useSessionStore();
const workspace = useWorkspaceStore();
const toasts = useToastStore();
const members = ref<Member[]>([]);
const invitations = ref<Invitation[]>([]);
const loading = ref(true);
const failed = ref(false);
const busy = ref(false);
const inviteRole = ref<MemberRole>("viewer");
const issuedLink = ref("");
const copied = ref(false);
const removing = ref<Member | null>(null);

const callerRole = computed(() => workspace.current?.role);
const grantable = computed(() => grantableRoles(callerRole.value));

function roleOptions(member: Member) {
  const roles = grantable.value.includes(member.role) ? grantable.value : [member.role, ...grantable.value];
  return roles.map((role) => ({ value: role, label: roleCopy().names[role], disabled: busy.value }));
}

function displayName(member: Member) {
  return member.name || member.email || member.username;
}

function when(value: string) {
  return new Intl.DateTimeFormat(intlLocale(), { dateStyle: "medium" }).format(new Date(value));
}

function fail(error: unknown) {
  toasts.error(teamMessage(error instanceof TelemetryApiError ? error.code : "failed"));
}

async function load() {
  try {
    const result = await session.withFreshAccess((token) => getMembers(token));
    members.value = result.results;
    invitations.value = result.invitations;
    failed.value = false;
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
}

async function changeRole(member: Member, role: MemberRole) {
  if (role === member.role) return;
  busy.value = true;
  try {
    const result = await session.withFreshAccess((token) => changeMemberRole(token, member.id, role));
    members.value = members.value.map((item) => (item.id === member.id ? result.member : item));
    toasts.success(words().changed(displayName(member)));
  } catch (error) {
    fail(error);
    members.value = [...members.value];
  } finally {
    busy.value = false;
  }
}

async function removeConfirmed() {
  const member = removing.value;
  removing.value = null;
  if (!member) return;
  busy.value = true;
  try {
    await session.withFreshAccess((token) => removeMember(token, member.id));
    members.value = members.value.filter((item) => item.id !== member.id);
    toasts.success(words().removed(displayName(member)));
  } catch (error) {
    fail(error);
  } finally {
    busy.value = false;
  }
}

async function invite() {
  busy.value = true;
  try {
    const result = await session.withFreshAccess((token) => inviteMember(token, inviteRole.value));
    issuedLink.value = invitationLink(window.location.origin, result.token);
    copied.value = false;
    invitations.value = [result.invitation, ...invitations.value];
  } catch (error) {
    fail(error);
  } finally {
    busy.value = false;
  }
}

async function cancelInvitation(invitation: Invitation) {
  try {
    await session.withFreshAccess((token) => revokeInvitation(token, invitation.id));
    invitations.value = invitations.value.filter((item) => item.id !== invitation.id);
    toasts.success(words().cancelled);
  } catch (error) {
    fail(error);
  }
}

async function copyLink() {
  try {
    await navigator.clipboard.writeText(issuedLink.value);
    copied.value = true;
  } catch {
    toasts.error(words().copyFailed);
  }
}

onMounted(load);
</script>

<template>
  <LoadingSkeleton v-if="loading" variant="records" :lines="4" />
  <p v-else-if="failed" class="team-error" role="alert">{{ words().loadFailed }}</p>
  <div v-else class="team-grid">
    <section class="team-card" aria-labelledby="members-title">
      <div class="dash-section-head"><h2 id="members-title">{{ words().members }}</h2><span class="team-count">{{ words().count(members.length) }}</span></div>
      <ul class="team-list">
        <li v-for="member in members" :key="member.id">
          <div>
            <strong :id="`member-${member.id}`">{{ displayName(member) }}<template v-if="member.is_self"> ({{ words().you }})</template></strong>
            <span>{{ member.email || member.username }}</span>
          </div>
          <template v-if="canEditMember(callerRole, member)">
            <div class="team-select">
              <SelectMenu :model-value="member.role" :options="roleOptions(member)" :labelledby="`member-${member.id}`"
                          @update:model-value="(role) => changeRole(member, role)" />
            </div>
            <button type="button" class="dash-btn dash-btn--quiet" :disabled="busy" @click="removing = member">{{ words().remove }}</button>
          </template>
          <span v-else class="team-role">{{ roleCopy().names[member.role] }}</span>
        </li>
      </ul>
    </section>

    <section class="team-card" aria-labelledby="invite-title">
      <div class="dash-section-head"><h2 id="invite-title">{{ words().invite }}</h2></div>
      <p class="team-note">{{ words().inviteNote }}</p>
      <div v-if="issuedLink" class="team-issued" role="status">
        <p><strong>{{ words().ready }}</strong> {{ words().readyNote }}</p>
        <div class="team-token">
          <code>{{ issuedLink }}</code>
          <button type="button" class="dash-btn dash-btn--quiet" @click="copyLink">{{ copied ? words().copied : words().copy }}</button>
        </div>
        <button type="button" class="dash-link" @click="issuedLink = ''">{{ words().hide }}</button>
      </div>
      <form class="team-invite" @submit.prevent="invite">
        <fieldset>
          <legend>{{ words().role }}</legend>
          <label v-for="role in grantable" :key="role" class="team-option" :class="{ 'team-option--on': inviteRole === role }">
            <input v-model="inviteRole" type="radio" name="invite-role" :value="role" />
            <span><strong>{{ roleCopy().names[role] }}</strong>{{ roleCopy().hints[role] }}</span>
          </label>
        </fieldset>
        <button type="submit" class="dash-btn" :disabled="busy">{{ busy ? words().creating : words().create }}</button>
      </form>

      <h3 class="team-subhead">{{ words().open }}</h3>
      <ul v-if="invitations.length" class="team-list">
        <li v-for="invitation in invitations" :key="invitation.id">
          <div><strong>{{ roleCopy().names[invitation.role] }}</strong><span>{{ words().until(when(invitation.expires_at)) }}</span></div>
          <button type="button" class="dash-btn dash-btn--quiet" @click="cancelInvitation(invitation)">{{ words().cancel }}</button>
        </li>
      </ul>
      <p v-else class="team-note">{{ words().noInvites }}</p>
    </section>
  </div>

  <ConfirmDialog :open="Boolean(removing)" :title="words().removeTitle" :confirm-label="words().removeConfirm" @confirm="removeConfirmed" @cancel="removing = null">
    {{ removing ? words().removeBody(displayName(removing)) : "" }}
  </ConfirmDialog>
</template>

<style scoped>
.team-intro { margin: 0 0 20px; color: var(--color-muted); font-size: var(--text-base); line-height: 1.6; }
.team-grid { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); gap: 20px; align-items: start; }
.team-card { display: flex; flex-direction: column; gap: 16px; padding: 22px 24px; border: 1px solid var(--color-line); border-radius: var(--radius-lg); background: var(--color-card); }
.team-count { color: var(--color-muted); font-size: var(--text-sm); }
.team-list { display: grid; margin: 0; padding: 0; border-top: 1px solid var(--color-line); list-style: none; }
.team-list li { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; padding: 12px 2px; border-bottom: 1px solid var(--color-line); }
.team-list li > div { display: grid; flex: 1 1 12rem; gap: 3px; min-width: 0; }
.team-list strong { color: var(--color-heading); font-size: var(--text-base); font-weight: 600; overflow-wrap: anywhere; }
.team-list span { color: var(--color-muted); font-size: var(--text-sm); overflow-wrap: anywhere; }
.team-select { width: 11rem; }
.team-list .dash-btn, .team-token .dash-btn { min-height: 38px; padding: 0 14px; flex: none; }
.team-role { padding: 4px 10px; border-radius: 999px; background: var(--color-surface-alt); color: var(--color-heading) !important; font-weight: 600; }
.team-note { margin: 0; color: var(--color-muted); font-size: var(--text-base); line-height: 1.6; }
.team-error { margin: 0; color: var(--color-danger); font-size: var(--text-base); }
.team-invite { display: grid; gap: 14px; }
.team-invite fieldset { display: grid; gap: 8px; margin: 0; padding: 0; border: 0; }
.team-invite legend { margin-bottom: 8px; color: var(--color-heading); font-size: var(--text-base); font-weight: 600; }
.team-option { display: flex; gap: 10px; align-items: flex-start; padding: 10px 12px; border: 1px solid var(--color-line); border-radius: var(--radius-lg); cursor: pointer; }
.team-option--on { border-color: var(--color-primary); background: var(--color-surface-alt); }
.team-option input { margin-top: 3px; }
.team-option span { display: grid; gap: 2px; color: var(--color-muted); font-size: var(--text-sm); line-height: 1.5; }
.team-option strong { color: var(--color-heading); font-size: var(--text-base); }
.team-issued { display: grid; gap: 10px; padding: 14px; border: 1px solid var(--color-primary); border-radius: var(--radius-lg); background: var(--color-surface-alt); }
.team-issued p { margin: 0; color: var(--color-ink); font-size: var(--text-base); line-height: 1.5; }
.team-token { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.team-token code { flex: 1; min-width: 0; padding: 10px 12px; border-radius: var(--radius-md); background: var(--color-card); color: var(--color-heading); font-size: var(--text-sm); overflow-wrap: anywhere; word-break: break-all; }
.team-subhead { margin: 6px 0 0; color: var(--color-heading); font-size: var(--text-base); font-weight: 600; }
@media (max-width: 900px) { .team-grid { grid-template-columns: 1fr; } }
</style>
