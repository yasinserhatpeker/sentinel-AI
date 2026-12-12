import { defineCopy } from "../i18n";
import type { AuditEntry, MemberRole } from "./types";

export const MEMBER_ROLES: MemberRole[] = ["owner", "admin", "operator", "viewer"];

/** Role names and what each may do, in plain words. */
export const roleCopy = defineCopy({
  tr: {
    names: { owner: "Sahip", admin: "Yönetici", operator: "Operatör", viewer: "İzleyici" } as Record<MemberRole, string>,
    hints: {
      owner: "Her şeyi yapabilir. Projeyi sıfırlayabilir ve geçmişi dışa aktarabilir.",
      admin: "Ekibi ve anahtarları yönetir, proje adını değiştirir.",
      operator: "Olayları üstlenir ve kapatır.",
      viewer: "Yalnızca görür, hiçbir şeyi değiştiremez.",
    } as Record<MemberRole, string>,
  },
  en: {
    names: { owner: "Owner", admin: "Admin", operator: "Operator", viewer: "Viewer" } as Record<MemberRole, string>,
    hints: {
      owner: "Can do everything, including resetting the project and exporting the history.",
      admin: "Manages the team and keys, and can rename the project.",
      operator: "Takes on and closes incidents.",
      viewer: "Can see everything but can't change anything.",
    } as Record<MemberRole, string>,
  },
});

/** Roles the caller may hand out: owners and the superuser any, admins all but owner. */
export function grantableRoles(callerRole: string | undefined): MemberRole[] {
  if (callerRole === "owner" || callerRole === "superuser") return MEMBER_ROLES;
  if (callerRole === "admin") return MEMBER_ROLES.filter((role) => role !== "owner");
  return [];
}

/** Whether the caller may change or remove this member; the server still decides. */
export function canEditMember(callerRole: string | undefined, member: { role: MemberRole; is_self: boolean }): boolean {
  if (callerRole === "owner" || callerRole === "superuser") return true;
  return callerRole === "admin" && !member.is_self && member.role !== "owner";
}

/** The link an invitee opens. The token sits after `#`, so it never reaches a server log. */
export function invitationLink(origin: string, token: string): string {
  return `${origin}/katil#${token}`;
}

export const teamMessages = defineCopy({
  tr: {
    workspace_last_owner: "Projede en az bir sahip kalmalı. Önce başka birini sahip yapın.",
    member_owner_change_forbidden: "Sahip rolünü yalnızca bir sahip verebilir ya da değiştirebilir.",
    member_self_change_forbidden: "Kendi rolünüzü değiştiremezsiniz.",
    workspace_role_forbidden: "Rolünüz bu işlem için yetkili değil.",
    demo_workspace_readonly: "Demo projesinin ekibi değiştirilemez.",
    invitation_not_found: "Bu davet bağlantısı geçerli değil.",
    invitation_expired: "Bu davetin süresi dolmuş. Yeni bir bağlantı isteyin.",
    invitation_revoked: "Bu davet iptal edilmiş.",
    invitation_accepted: "Bu davet zaten kullanılmış.",
    workspace_member_exists: "Bu projenin zaten üyesisiniz.",
    plan_feature_unavailable: "Dışa aktarma Enterprise planında kullanılabilir.",
    failed: "İşlem tamamlanamadı. Biraz sonra tekrar deneyin.",
  },
  en: {
    workspace_last_owner: "A project needs at least one owner. Make someone else an owner first.",
    member_owner_change_forbidden: "Only an owner can grant or change the owner role.",
    member_self_change_forbidden: "You can't change your own role.",
    workspace_role_forbidden: "Your role does not allow this.",
    demo_workspace_readonly: "The demo project's team can't be changed.",
    invitation_not_found: "This invitation link isn't valid.",
    invitation_expired: "This invitation has expired. Ask for a new link.",
    invitation_revoked: "This invitation was cancelled.",
    invitation_accepted: "This invitation has already been used.",
    workspace_member_exists: "You're already a member of this project.",
    plan_feature_unavailable: "Export is available on the Enterprise plan.",
    failed: "That didn't work. Try again in a moment.",
  },
});

export function teamMessage(code: string): string {
  const messages = teamMessages() as Record<string, string>;
  return messages[code] ?? messages.failed;
}

const auditCopy = defineCopy({
  tr: {
    someone: "Sistem",
    status: { open: "açık", investigating: "inceleniyor", resolved: "kapatıldı" } as Record<string, string>,
    actions: {
      "incident.status_changed": (s: Summary) => `bir olayı "${statusName(s.to)}" olarak işaretledi`,
      "incident.analysis_requested": () => "bir olay için Sentinel önerisi istedi",
      "incident.owner_changed": (s: Summary) => (s.to ? "bir olayın sahibini değiştirdi" : "bir olayın sahibini kaldırdı"),
      "key.created": (s: Summary) => `"${s.label || s.prefix}" anahtarını oluşturdu`,
      "key.revoked": (s: Summary) => `snt_${s.prefix} anahtarını iptal etti`,
      "workspace.created": (s: Summary) => `"${s.name}" projesini oluşturdu`,
      "workspace.renamed": (s: Summary) => `projenin adını "${s.from}" yerine "${s.to}" yaptı`,
      "workspace.reset": (s: Summary) => `projeyi sıfırladı (${s.revoked_keys} anahtar iptal edildi)`,
      "workspace.retention_changed": (s: Summary) => `geçmişin saklanma süresini ${s.from} günden ${s.to} güne değiştirdi`,
      "member.invited": (s: Summary) => `${roleName(s.role)} rolüyle bir davet bağlantısı oluşturdu`,
      "member.invitation_revoked": (s: Summary) => `${roleName(s.role)} davetini iptal etti`,
      "member.joined": (s: Summary) => `ekibe ${roleName(s.role)} olarak katıldı`,
      "member.role_changed": (s: Summary) => `${s.username} kişisinin rolünü ${roleName(s.from)} yerine ${roleName(s.to)} yaptı`,
      "member.removed": (s: Summary) => `${s.username} kişisini ekipten çıkardı`,
      "fault.started": (s: Summary) => `${s.service} üzerinde bir deney başlattı`,
      "fault.stopped": (s: Summary) => `${s.service} üzerindeki deneyi durdurdu`,
      "fault.repeated": (s: Summary) => `${s.service} üzerindeki deneyi tekrarladı`,
      "model.trained": (s: Summary) => `${s.service} servisinin olağan davranışını yeniden öğrendi`,
      "model.activated": (s: Summary) => `${s.service} için güncel olağan davranışı kullanmaya başladı`,
      "notification.channel_created": (s: Summary) => `"${s.name}" bildirim kanalını ekledi`,
      "notification.channel_updated": (s: Summary) => `"${s.name}" bildirim kanalını değiştirdi`,
      "notification.channel_deleted": (s: Summary) => `"${s.name}" bildirim kanalını sildi`,
      "notification.channel_tested": (s: Summary) => `"${s.name}" kanalına test mesajı gönderdi`,
      "sso.configured": (s: Summary) => `kurumsal girişi kurdu (${s.issuer_host})`,
      "sso.updated": (s: Summary) => `kurumsal giriş ayarlarını değiştirdi (${s.issuer_host})`,
      "sso.removed": (s: Summary) => `kurumsal girişi kaldırdı (${s.issuer_host})`,
      "sso.signed_in": () => "kurumsal girişle oturum açtı",
      "sso.sign_in_refused": () => "kurumsal giriş denemesi reddedildi",
      "sso.linked": () => "şirket hesabını bağladı",
      "fault.targets_changed": (s: Summary) => `deneylerde kullanılabilecek servis listesini güncelledi (${s.targets} servis)`,
      "service_map.changed": (s: Summary) => `servis haritasını güncelledi (${s.services} servis, ${s.edges} bağlantı)`,
      "account.signed_in": () => "oturum açtı",
      "account.profile_updated": () => "profilini güncelledi",
      "account.sign_in_failed": () => "başarısız bir giriş denemesi kaydetti",
    } as Record<string, (s: Summary) => string>,
    other: () => "bir ayarı değiştirdi",
  },
  en: {
    someone: "The system",
    status: { open: "open", investigating: "investigating", resolved: "closed" } as Record<string, string>,
    actions: {
      "incident.status_changed": (s: Summary) => `marked an incident as "${statusName(s.to)}"`,
      "incident.analysis_requested": () => "asked for a Sentinel suggestion on an incident",
      "incident.owner_changed": (s: Summary) => (s.to ? "changed who handles an incident" : "removed the owner of an incident"),
      "key.created": (s: Summary) => `created the key "${s.label || s.prefix}"`,
      "key.revoked": (s: Summary) => `revoked the key snt_${s.prefix}`,
      "workspace.created": (s: Summary) => `created the project "${s.name}"`,
      "workspace.renamed": (s: Summary) => `renamed the project from "${s.from}" to "${s.to}"`,
      "workspace.reset": (s: Summary) => `reset the project (${s.revoked_keys} keys revoked)`,
      "workspace.retention_changed": (s: Summary) => `changed how long the history is kept from ${s.from} to ${s.to} days`,
      "member.invited": (s: Summary) => `created an invitation link for the ${roleName(s.role)} role`,
      "member.invitation_revoked": (s: Summary) => `cancelled an invitation for the ${roleName(s.role)} role`,
      "member.joined": (s: Summary) => `joined the team as ${roleName(s.role)}`,
      "member.role_changed": (s: Summary) => `changed ${s.username}'s role from ${roleName(s.from)} to ${roleName(s.to)}`,
      "member.removed": (s: Summary) => `removed ${s.username} from the team`,
      "fault.started": (s: Summary) => `started an experiment on ${s.service}`,
      "fault.stopped": (s: Summary) => `stopped the experiment on ${s.service}`,
      "fault.repeated": (s: Summary) => `repeated the experiment on ${s.service}`,
      "model.trained": (s: Summary) => `relearned the usual behaviour of ${s.service}`,
      "model.activated": (s: Summary) => `started using the updated usual behaviour for ${s.service}`,
      "notification.channel_created": (s: Summary) => `added the notification channel "${s.name}"`,
      "notification.channel_updated": (s: Summary) => `changed the notification channel "${s.name}"`,
      "notification.channel_deleted": (s: Summary) => `deleted the notification channel "${s.name}"`,
      "notification.channel_tested": (s: Summary) => `sent a test message to "${s.name}"`,
      "sso.configured": (s: Summary) => `set up company sign-in (${s.issuer_host})`,
      "sso.updated": (s: Summary) => `changed the company sign-in settings (${s.issuer_host})`,
      "sso.removed": (s: Summary) => `removed company sign-in (${s.issuer_host})`,
      "sso.signed_in": () => "signed in with company sign-in",
      "sso.sign_in_refused": () => "a company sign-in attempt was refused",
      "sso.linked": () => "linked their company account",
      "fault.targets_changed": (s: Summary) => `updated which services experiments can use (${s.targets} services)`,
      "service_map.changed": (s: Summary) => `updated the service map (${s.services} services, ${s.edges} connections)`,
      "account.signed_in": () => "signed in",
      "account.profile_updated": () => "updated their profile",
      "account.sign_in_failed": () => "recorded a failed sign-in attempt",
    } as Record<string, (s: Summary) => string>,
    other: () => "changed a setting",
  },
});

type Summary = AuditEntry["summary"];

function roleName(role: unknown): string {
  return roleCopy().names[role as MemberRole] ?? String(role ?? "");
}

function statusName(status: unknown): string {
  return auditCopy().status[String(status)] ?? String(status ?? "");
}

/** One history line in plain words: who did what. */
export function describeAuditEntry(entry: Pick<AuditEntry, "actor" | "action" | "summary">): string {
  const words = auditCopy();
  const describe = words.actions[entry.action];
  return `${entry.actor ?? words.someone} ${describe ? describe(entry.summary) : words.other()}`;
}
