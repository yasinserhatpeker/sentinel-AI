# Incident notifications

Spec: `incident-notifications`.

SentinelAI tells people about incidents in two ways:

- **Bildirimler (Notifications):** an inbox in the dashboard for each member and project.
  The side menu shows the unread count.
- **Slack and Microsoft Teams:** messages posted to channels a project owner or admin
  adds on the **Ayarlar (Settings)** page.

Three events are sent: an incident opened, its severity raised, and it resolved
(automatically or by a person).

## Turning it on (operator)

1. Generate an encryption key and put it in `.env`. Webhook addresses are stored
   encrypted with it:

   ```bash
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```

   ```
   SENTINEL_NOTIFICATION_KEY=<the printed value>
   SENTINEL_PUBLIC_URL=https://sentinel.example.com
   ```

   To rotate the key, put the new one first and keep the old one after a comma until
   every channel has been saved again.
2. `SENTINEL_NOTIFICATIONS_ENABLED=false` stops every Slack and Teams message, test
   messages included. The in-app inbox keeps working.

Without `SENTINEL_NOTIFICATION_KEY` no channel can be added. The inbox works without it.

## Adding a channel (project owner or admin)

- **Slack:** create an Incoming Webhook for the channel. The address starts with
  `https://hooks.slack.com/services/`.
- **Teams:** in the channel, open *Workflows* and choose "Post to a channel when a webhook
  request is received". Copy the address it gives you.

Paste the address on Ayarlar → Bildirim kanalları, choose the events, the lowest severity
and the message language, then send a test message.

## What a message contains

Project name, root service, affected services (up to 10), severity, start and resolve
time, and a link to the incident. Nothing else leaves SentinelAI: no metric values, no
logs or traces, no finding text.

## Guarantees

- At most one message per channel, incident, event and severity. A raise from warning
  to critical is still sent.
- A resolution is sent only to channels that received the opening.
- A failed message is retried after 30 seconds, 2 minutes and 10 minutes, or after the
  wait the provider asks for. The result is shown next to the channel.
- Webhook addresses are accepted only over HTTPS on Slack's and Microsoft's own hosts.
  They are never shown again, logged or written to the change history.
- Inbox entries and delivery records are deleted after 90 days.
