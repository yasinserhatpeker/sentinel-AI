import { defineCopy } from "../i18n";
import type { InboxItem, NotificationChannel, NotificationEvent } from "./types";

export const notificationCopy = defineCopy({
  tr: {
    events: { "incident.opened": "Olay açıldı", "incident.severity_raised": "Şiddeti arttı", "incident.resolved": "Olay kapandı" } as Record<NotificationEvent, string>,
    severities: { warning: "Uyarı ve üstü", critical: "Yalnızca kritik" } as Record<string, string>,
    severity: { warning: "Uyarı", critical: "Kritik", normal: "Normal" } as Record<string, string>,
    line: {
      "incident.opened": (service: string) => `${service} üzerinde yeni bir olay açıldı`,
      "incident.severity_raised": (service: string) => `${service} olayının şiddeti arttı`,
      "incident.resolved": (service: string) => `${service} olayı kapandı`,
    } as Record<NotificationEvent, (service: string) => string>,
    gone: "silinmiş bir olay",
    kinds: { slack: "Slack", teams: "Microsoft Teams" } as Record<string, string>,
    delivery: {
      none: "Henüz mesaj gönderilmedi",
      sent: (at: string) => `Son mesaj ${at} gönderildi`,
      pending: "Mesaj gönderiliyor",
      failed: (at: string, code: string) => `Son mesaj ${at} gönderilemedi (${code})`,
    },
    errors: {
      notification_url_invalid: "Bu adres kabul edilmedi. Slack veya Teams'te oluşturduğunuz webhook adresini olduğu gibi yapıştırın.",
      notification_name_invalid: "Kanala 64 karakteri geçmeyen bir ad verin.",
      notification_events_invalid: "En az bir olay seçin.",
      notification_channel_limit: "Bir projeye en fazla 20 kanal eklenebilir.",
      notifications_unavailable: "Bildirim kanalları bu kurulumda kapalı. Yöneticinizden SENTINEL_NOTIFICATION_KEY ayarını isteyin.",
      notifications_disabled: "Mesaj gönderimi bu kurulumda kapatılmış.",
      workspace_role_forbidden: "Bu işlem için yetkiniz yok.",
    } as Record<string, string>,
    failed: "İşlem tamamlanamadı. Tekrar deneyin.",
  },
  en: {
    events: { "incident.opened": "Incident opened", "incident.severity_raised": "Severity raised", "incident.resolved": "Incident resolved" } as Record<NotificationEvent, string>,
    severities: { warning: "Warning and above", critical: "Critical only" } as Record<string, string>,
    severity: { warning: "Warning", critical: "Critical", normal: "Normal" } as Record<string, string>,
    line: {
      "incident.opened": (service: string) => `A new incident opened on ${service}`,
      "incident.severity_raised": (service: string) => `The incident on ${service} got more severe`,
      "incident.resolved": (service: string) => `The incident on ${service} is resolved`,
    } as Record<NotificationEvent, (service: string) => string>,
    gone: "a deleted incident",
    kinds: { slack: "Slack", teams: "Microsoft Teams" } as Record<string, string>,
    delivery: {
      none: "No message sent yet",
      sent: (at: string) => `Last message sent ${at}`,
      pending: "Sending a message",
      failed: (at: string, code: string) => `Last message failed ${at} (${code})`,
    },
    errors: {
      notification_url_invalid: "This address wasn't accepted. Paste the webhook address from Slack or Teams exactly as it is.",
      notification_name_invalid: "Give the channel a name of up to 64 characters.",
      notification_events_invalid: "Choose at least one event.",
      notification_channel_limit: "A project can have up to 20 channels.",
      notifications_unavailable: "Notification channels are off on this installation. Ask your administrator to set SENTINEL_NOTIFICATION_KEY.",
      notifications_disabled: "Sending messages is turned off on this installation.",
      workspace_role_forbidden: "You don't have permission for this.",
    } as Record<string, string>,
    failed: "That didn't work. Try again.",
  },
});

/** One inbox line in plain words. */
export function inboxLine(item: Pick<InboxItem, "event" | "root_service">): string {
  const words = notificationCopy();
  return words.line[item.event](item.root_service ?? words.gone);
}

export function deliveryLine(channel: Pick<NotificationChannel, "last_delivery">, format: (iso: string) => string): string {
  const words = notificationCopy().delivery;
  const last = channel.last_delivery;
  if (!last) return words.none;
  if (last.status === "pending") return words.pending;
  return last.status === "sent" ? words.sent(format(last.at)) : words.failed(format(last.at), last.error_code);
}

export function notificationError(code: string): string {
  const words = notificationCopy();
  return words.errors[code] ?? words.failed;
}

/** The menu shows at most "99+". */
export function unreadBadge(count: number): string {
  return count > 99 ? "99+" : String(count);
}

const bellWords = defineCopy({
  tr: {
    one: (line: string) => `Yeni bildirim: ${line}`,
    many: (count: number) => `${count} yeni bildirim`,
    now: "az önce",
  },
  en: {
    one: (line: string) => `New notification: ${line}`,
    many: (count: number) => `${count} new notifications`,
    now: "just now",
  },
});

/** The in-app notice for notifications that arrived since the last check. */
export function arrivalNotice(arrived: { items: Pick<InboxItem, "event" | "root_service">[]; count: number }): string {
  const words = bellWords();
  return arrived.count === 1 && arrived.items[0] ? words.one(inboxLine(arrived.items[0])) : words.many(arrived.count);
}

/** "5 dk önce" / "5 min ago" for the last week, a date after that. */
export function relativeTime(iso: string, locale: string, now: number = Date.now()): string {
  const seconds = Math.round((new Date(iso).getTime() - now) / 1000);
  if (Math.abs(seconds) < 60) return bellWords().now;
  const format = new Intl.RelativeTimeFormat(locale, { numeric: "auto", style: "short" });
  const minutes = Math.round(seconds / 60);
  if (Math.abs(minutes) < 60) return format.format(minutes, "minute");
  const hours = Math.round(minutes / 60);
  if (Math.abs(hours) < 24) return format.format(hours, "hour");
  const days = Math.round(hours / 24);
  if (Math.abs(days) < 7) return format.format(days, "day");
  return new Intl.DateTimeFormat(locale, { dateStyle: "medium" }).format(new Date(iso));
}
