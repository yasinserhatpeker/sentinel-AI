"""Authentication for local demo services, kept separate from human JWT sessions."""

from __future__ import annotations

import secrets
import hashlib
import hmac
from dataclasses import dataclass

from django.conf import settings
from rest_framework import authentication, exceptions


@dataclass(frozen=True)
class DemoServicePrincipal:
    """Minimal authenticated identity; it deliberately has no Django permissions.

    ``workspace`` is None for the demo stack's own machine identities.
    """

    name: str = "local-demo-telemetry"
    is_authenticated: bool = True
    workspace: object = None


class DemoTelemetryTokenAuthentication(authentication.BaseAuthentication):
    """Accept a local machine signature derived from the Django secret, never a browser session."""

    header_name = "HTTP_X_TELEMETRY_SIGNATURE"

    @staticmethod
    def expected_signature() -> str:
        return hmac.new(
            settings.SECRET_KEY.encode(), b"sentinelai-local-telemetry-v1", hashlib.sha256
        ).hexdigest()

    def authenticate(self, request):
        supplied = request.META.get(self.header_name)
        if supplied is None:
            return None

        if not secrets.compare_digest(supplied, self.expected_signature()):
            raise exceptions.AuthenticationFailed("authentication_failed")
        return (DemoServicePrincipal(), None)

    def authenticate_header(self, _request) -> str:
        return "SentinelAI-HMAC"


OTLP_COLLECTOR_PRINCIPAL = "otlp-collector"
OTLP_MIN_KEY_LENGTH = 32


class OtlpIngestDisabled(exceptions.APIException):
    status_code = 503
    default_detail = "otlp_ingest_disabled"
    default_code = "otlp_ingest_disabled"


WORKSPACE_KEY_PRINCIPAL = "workspace-ingestion-key"
KEY_USE_RECORD_INTERVAL_SECONDS = 60


def authenticate_workspace_key(token: str):
    """Resolve ``snt_<prefix>_<secret>`` to an active key; None when it is not that format."""

    from django.utils import timezone

    from ..models import IngestionKey, hash_ingestion_secret

    parts = token.split("_", 2)
    if len(parts) != 3 or parts[0] != "snt" or not parts[1] or not parts[2]:
        return None
    key = IngestionKey.objects.select_related("workspace").filter(prefix=parts[1]).first()
    supplied_hash = hash_ingestion_secret(parts[2])
    if key is None or key.revoked_at is not None or not secrets.compare_digest(supplied_hash, key.secret_hash):
        raise exceptions.AuthenticationFailed("authentication_failed")
    now = timezone.now()
    if key.last_used_at is None or (now - key.last_used_at).total_seconds() >= KEY_USE_RECORD_INTERVAL_SECONDS:
        IngestionKey.objects.filter(pk=key.pk).update(last_used_at=now)
    return DemoServicePrincipal(name=WORKSPACE_KEY_PRINCIPAL, workspace=key.workspace)


class WorkspaceIngestionKeyAuthentication(authentication.BaseAuthentication):
    """Bearer ``snt_`` key issued to a workspace; other bearer values are left to the next class."""

    def authenticate(self, request):
        scheme, _, supplied = request.META.get("HTTP_AUTHORIZATION", "").partition(" ")
        if scheme.lower() != "bearer" or not supplied.strip().startswith("snt_"):
            return None
        principal = authenticate_workspace_key(supplied.strip())
        return (principal, None) if principal is not None else None

    def authenticate_header(self, _request) -> str:
        return "Bearer"


class OtlpIngestKeyAuthentication(authentication.BaseAuthentication):
    """Bearer key for an OpenTelemetry Collector; never a browser session or a JWT.

    A workspace ``snt_`` key is accepted even when the demo collector key is unset.
    """

    def authenticate(self, request):
        scheme, _, supplied = request.META.get("HTTP_AUTHORIZATION", "").partition(" ")
        if scheme.lower() == "bearer" and supplied.strip().startswith("snt_"):
            principal = authenticate_workspace_key(supplied.strip())
            if principal is not None:
                return (principal, None)
        expected = getattr(settings, "OTLP_INGEST_KEY", "") or ""
        if len(expected) < OTLP_MIN_KEY_LENGTH:
            raise OtlpIngestDisabled()
        if scheme.lower() != "bearer" or not supplied:
            return None
        if not secrets.compare_digest(supplied.strip().encode(), expected.encode()):
            raise exceptions.AuthenticationFailed("authentication_failed")
        return (DemoServicePrincipal(name=OTLP_COLLECTOR_PRINCIPAL), None)

    def authenticate_header(self, _request) -> str:
        return "Bearer"
