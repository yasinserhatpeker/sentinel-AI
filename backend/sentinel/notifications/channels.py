"""Channel rules: which webhook URLs are accepted, how they are stored, what a channel wants.

A Slack or Teams incoming-webhook URL embeds its own credential, so it is accepted only on the
provider's hosts over HTTPS, stored encrypted, and shown back only as a short hint.
"""

from __future__ import annotations

from urllib.parse import urlsplit

from django.conf import settings

from ..models import NOTIFICATION_EVENTS, NOTIFICATION_SEVERITIES

URL_MAX_LENGTH = 2048
NAME_MAX_LENGTH = 64
SLACK_HOSTS = ("hooks.slack.com",)
SLACK_PATHS = ("/services/", "/triggers/", "/workflows/")
TEAMS_HOST_SUFFIXES = (".webhook.office.com", ".logic.azure.com", ".environment.api.powerplatform.com")
SEVERITY_RANK = {"normal": 0, "warning": 1, "critical": 2}


class ChannelInvalid(ValueError):
    """The code is the API error code."""


class NotificationsUnavailable(RuntimeError):
    pass


def validate_url(kind: str, url) -> str:
    if not isinstance(url, str) or not url or len(url) > URL_MAX_LENGTH or url != url.strip():
        raise ChannelInvalid("notification_url_invalid")
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or parts.username or parts.password or parts.port not in (None, 443) or parts.fragment:
        raise ChannelInvalid("notification_url_invalid")
    if kind == "slack":
        allowed = host in SLACK_HOSTS and parts.path.startswith(SLACK_PATHS)
    elif kind == "teams":
        allowed = host.endswith(TEAMS_HOST_SUFFIXES)
    else:
        raise ChannelInvalid("notification_kind_invalid")
    if not allowed:
        raise ChannelInvalid("notification_url_invalid")
    return url


def url_hint(url: str) -> str:
    """Host and the last four characters: enough to recognise a channel, useless to post to it."""

    return f"{urlsplit(url).hostname}/…{url[-4:]}"


def validate_events(events) -> list[str]:
    if not isinstance(events, list) or not events or any(item not in NOTIFICATION_EVENTS for item in events):
        raise ChannelInvalid("notification_events_invalid")
    return [item for item in NOTIFICATION_EVENTS if item in events]


def validate_severity(value) -> str:
    if value not in NOTIFICATION_SEVERITIES:
        raise ChannelInvalid("notification_severity_invalid")
    return value


def validate_name(value) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > NAME_MAX_LENGTH:
        raise ChannelInvalid("notification_name_invalid")
    return value.strip()


def wants(events: list[str], min_severity: str, event: str, severity: str) -> bool:
    return event in events and SEVERITY_RANK.get(severity, 0) >= SEVERITY_RANK.get(min_severity, 1)


def _fernet():
    from cryptography.fernet import Fernet, MultiFernet

    keys = [item.strip() for item in (settings.NOTIFICATION_KEY or "").split(",") if item.strip()]
    if not keys:
        raise NotificationsUnavailable("notifications_unavailable")
    try:
        return MultiFernet([Fernet(key.encode()) for key in keys])
    except (ValueError, TypeError) as error:
        raise NotificationsUnavailable("notifications_unavailable") from error


def encrypt_url(url: str) -> str:
    return _fernet().encrypt(url.encode()).decode()


def decrypt_url(token: str) -> str:
    from cryptography.fernet import InvalidToken

    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken as error:
        raise NotificationsUnavailable("notification_key_mismatch") from error
