"""Message bodies for Slack and Teams (notification-message.v1).

Only a fixed list of fields leaves SentinelAI: project name, root service, affected services,
severity, start and resolve time, and a link. No metric values, finding text, logs or traces
(enterprise egress rule). Everything is plain text; nothing from a service name is rendered
as markup.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from django.conf import settings

MESSAGE_VERSION = "notification-message.v1"
SERVICES_SHOWN = 10

COPY = {
    "tr": {
        "incident.opened": "{root} servisinde yeni olay",
        "incident.severity_raised": "{root} servisindeki olayın şiddeti arttı",
        "incident.resolved": "{root} servisindeki olay kapandı",
        "test": "SentinelAI test mesajı",
        "test_body": "Bu kanal SentinelAI bildirimlerini alacak şekilde bağlandı.",
        "project": "Proje", "severity": "Şiddet", "services": "Etkilenen servisler",
        "started": "Başlangıç", "resolved": "Kapanış", "open": "Olayı aç",
        "warning": "Uyarı", "critical": "Kritik", "normal": "Normal", "more": "ve {count} servis daha",
    },
    "en": {
        "incident.opened": "New incident on {root}",
        "incident.severity_raised": "Incident on {root} became more severe",
        "incident.resolved": "Incident on {root} resolved",
        "test": "SentinelAI test message",
        "test_body": "This channel is connected and will receive SentinelAI notifications.",
        "project": "Project", "severity": "Severity", "services": "Affected services",
        "started": "Started", "resolved": "Resolved", "open": "Open incident",
        "warning": "Warning", "critical": "Critical", "normal": "Normal", "more": "and {count} more",
    },
}


@dataclass(frozen=True)
class IncidentSummary:
    """The only incident fields a message may carry."""

    incident_id: str
    workspace_name: str
    root_service: str
    services: tuple[str, ...]
    severity: str
    started_at: datetime
    resolved_at: datetime | None


def _time(value: datetime | None) -> str:
    return value.strftime("%d.%m.%Y %H:%M UTC") if value else ""


def incident_link(incident_id: str) -> str:
    return f"{settings.PUBLIC_URL}/olaylar/{incident_id}"


def _facts(summary: IncidentSummary, event: str, text: dict) -> list[tuple[str, str]]:
    shown = list(summary.services[:SERVICES_SHOWN])
    services = ", ".join(shown)
    if len(summary.services) > SERVICES_SHOWN:
        services += " " + text["more"].format(count=len(summary.services) - SERVICES_SHOWN)
    facts = [
        (text["project"], summary.workspace_name),
        (text["severity"], text.get(summary.severity, summary.severity)),
        (text["services"], services or summary.root_service),
        (text["started"], _time(summary.started_at)),
    ]
    if event == "incident.resolved" and summary.resolved_at:
        facts.append((text["resolved"], _time(summary.resolved_at)))
    return facts


def _content(summary: IncidentSummary | None, event: str, language: str):
    text = COPY.get(language, COPY["tr"])
    if summary is None:
        return text["test"], [(text["project"], text["test_body"])], None, text
    title = text[event].format(root=summary.root_service)
    return title, _facts(summary, event, text), incident_link(summary.incident_id), text


def slack_body(summary: IncidentSummary | None, event: str, language: str) -> dict:
    title, facts, link, text = _content(summary, event, language)
    blocks = [
        {"type": "header", "text": {"type": "plain_text", "text": title[:150]}},
        {"type": "section", "fields": [{"type": "plain_text", "text": f"{label}: {value}"[:2000]} for label, value in facts]},
    ]
    if link:
        blocks.append({"type": "actions", "elements": [
            {"type": "button", "text": {"type": "plain_text", "text": text["open"]}, "url": link},
        ]})
    return {"text": title, "blocks": blocks}


def teams_body(summary: IncidentSummary | None, event: str, language: str) -> dict:
    title, facts, link, text = _content(summary, event, language)
    card = {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": [
            {"type": "TextBlock", "text": title, "weight": "Bolder", "size": "Medium", "wrap": True},
            {"type": "FactSet", "facts": [{"title": label, "value": value} for label, value in facts]},
        ],
    }
    if link:
        card["actions"] = [{"type": "Action.OpenUrl", "title": text["open"], "url": link}]
    return {"type": "message", "attachments": [
        {"contentType": "application/vnd.microsoft.card.adaptive", "contentUrl": None, "content": card},
    ]}


def body_for(kind: str, summary: IncidentSummary | None, event: str, language: str) -> dict:
    return slack_body(summary, event, language) if kind == "slack" else teams_body(summary, event, language)
