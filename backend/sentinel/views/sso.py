"""Single sign-on endpoints: provider settings, start, callback and account linking.

Spec oidc-single-sign-on. Start and callback are browser navigations, so every outcome is a
redirect: to the provider, to the dashboard, or to the login page with a fixed error code.
"""

from __future__ import annotations

import hashlib
import logging
import re
from datetime import timedelta
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseRedirect
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .. import audit
from ..auth import oidc
from ..auth.permissions import IsDashboardUser, require
from ..models import GROUP_MAPPING_LIMIT, SSO_SESSION_HOURS, ExternalIdentity, IdentityProvider, Workspace, WorkspaceMembership
from ..workspaces.resolution import WorkspaceScopedView
from .auth import PublicAuthAPIView, issue_session

logger = logging.getLogger(__name__)

FLOW_COOKIE = "sentinel_sso_flow"
FLOW_COOKIE_PATH = "/api/auth/v1/sso/"
RATE_LIMIT_PER_MINUTE = 30
ROLE_RANK = {"viewer": 1, "operator": 2, "admin": 3}
GROUP_CLAIM_PATTERN = re.compile(r"^[A-Za-z0-9_:./-]{1,64}$")


class SsoRejected(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "sso_invalid"
    default_code = "sso_invalid"


class SsoUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "sso_unavailable"
    default_code = "sso_unavailable"


# --- settings ---------------------------------------------------------------------------

def _settings_data(provider: IdentityProvider | None, *, full: bool) -> dict:
    if provider is None:
        return {"enabled": False, "require_sso": False, **({"redirect_uri": oidc.redirect_uri()} if full else {})}
    data = {"enabled": True, "require_sso": provider.require_sso}
    if full:
        data.update({
            "issuer": provider.issuer, "client_id": provider.client_id, "has_secret": bool(provider.client_secret_encrypted),
            "default_role": provider.default_role, "group_claim": provider.group_claim, "group_roles": provider.group_roles,
            "only_mapped_groups": provider.only_mapped_groups, "redirect_uri": oidc.redirect_uri(),
        })
    return data


def _validated(data: dict, existing: IdentityProvider | None) -> dict:
    def fail(code):
        raise SsoRejected(code)

    values = {}
    try:
        values["issuer"] = oidc.normalise_issuer(data.get("issuer"))
    except oidc.SsoError as error:
        fail(error.code)
    client_id = data.get("client_id")
    if not isinstance(client_id, str) or not client_id.strip() or len(client_id) > 255:
        fail("sso_client_invalid")
    values["client_id"] = client_id.strip()
    secret = data.get("client_secret")
    if secret is None or secret == "":
        if existing is None:
            fail("sso_client_invalid")
    elif not isinstance(secret, str) or len(secret) > 2048:
        fail("sso_client_invalid")
    else:
        values["client_secret"] = secret
    default_role = data.get("default_role", "viewer")
    if default_role not in ROLE_RANK:
        fail("sso_role_invalid")
    values["default_role"] = default_role
    group_claim = data.get("group_claim", "groups") or ""
    if group_claim and not GROUP_CLAIM_PATTERN.match(group_claim):
        fail("sso_group_claim_invalid")
    values["group_claim"] = group_claim
    group_roles = data.get("group_roles", [])
    if not isinstance(group_roles, list) or len(group_roles) > GROUP_MAPPING_LIMIT:
        fail("sso_group_roles_invalid")
    cleaned = []
    for item in group_roles:
        if (not isinstance(item, dict) or not isinstance(item.get("group"), str) or not item["group"].strip()
                or len(item["group"]) > 256 or item.get("role") not in ROLE_RANK):
            fail("sso_group_roles_invalid")
        cleaned.append({"group": item["group"].strip(), "role": item["role"]})
    values["group_roles"] = cleaned
    for flag in ("only_mapped_groups", "require_sso"):
        value = data.get(flag, False)
        if not isinstance(value, bool):
            fail("sso_flag_invalid")
        values[flag] = value
    if values["only_mapped_groups"] and not cleaned:
        fail("sso_group_roles_invalid")
    return values


class SsoSettingsView(WorkspaceScopedView):
    """The project's identity provider. Owners read and change it; others see only whether it is on."""

    permission_classes = [IsDashboardUser]

    def _provider(self, request):
        return IdentityProvider.objects.filter(workspace=request.workspace).first()

    def get(self, request):
        from ..auth.permissions import allowed, workspace_role

        full = allowed(workspace_role(request), "sso.manage")
        return Response(_settings_data(self._provider(request), full=full))

    def put(self, request):
        require(request, "sso.manage")
        if request.workspace.plan != Workspace.Plan.ENTERPRISE:
            raise SsoRejected("sso_plan_required")
        data = request.data if isinstance(request.data, dict) else {}
        existing = self._provider(request)
        values = _validated(data, existing)
        try:
            oidc.discover(values["issuer"], fresh=True)
            secret = oidc.encrypt_secret(values.pop("client_secret")) if "client_secret" in values else None
        except oidc.SsoError as error:
            if error.code == "sso_unavailable":
                raise SsoUnavailable() from error
            raise SsoRejected(error.code) from error
        with transaction.atomic():
            provider = existing or IdentityProvider(workspace=request.workspace)
            turning_on = values["require_sso"] and not (existing and existing.require_sso)
            for field, value in values.items():
                setattr(provider, field, value)
            if secret is not None:
                provider.client_secret_encrypted = secret
            if turning_on:
                provider.break_glass_user = request.user
            if not values["require_sso"]:
                provider.break_glass_user = None
            provider.save()
            audit.record("sso.updated" if existing else "sso.configured", actor=request.user, workspace=request.workspace,
                         target=provider, target_type="identity_provider",
                         summary={"issuer_host": urlsplit(provider.issuer).hostname, "default_role": provider.default_role,
                                  "require_sso": provider.require_sso})
        return Response(_settings_data(provider, full=True))

    def delete(self, request):
        require(request, "sso.manage")
        with transaction.atomic():
            provider = self._provider(request)
            if provider is not None:
                audit.record("sso.removed", actor=request.user, workspace=request.workspace, target=provider,
                             target_type="identity_provider", summary={"issuer_host": urlsplit(provider.issuer).hostname})
                provider.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- browser flow -----------------------------------------------------------------------

def _client_limited(request) -> bool:
    key = "sso-limit:" + hashlib.sha256(request.META.get("REMOTE_ADDR", "").encode()).hexdigest()
    count = cache.get(key, 0) + 1
    cache.set(key, count, 60)
    return count > RATE_LIMIT_PER_MINUTE


def _to_login(code: str) -> HttpResponseRedirect:
    response = HttpResponseRedirect(f"{settings.PUBLIC_URL}/login?sso_error={code}")
    response.delete_cookie(FLOW_COOKIE, path=FLOW_COOKIE_PATH)
    response["Cache-Control"] = "no-store"
    return response


def _to_provider(flow_id: str, url: str) -> HttpResponseRedirect:
    response = HttpResponseRedirect(url)
    response.set_cookie(FLOW_COOKIE, flow_id, max_age=oidc.FLOW_TTL, path=FLOW_COOKIE_PATH, httponly=True,
                        secure=not settings.DEBUG, samesite="Lax")
    response["Cache-Control"] = "no-store"
    return response


def _usable_provider(slug: str) -> IdentityProvider | None:
    provider = IdentityProvider.objects.select_related("workspace").filter(workspace__slug=slug).first()
    if provider is None or provider.workspace.plan != Workspace.Plan.ENTERPRISE or not settings.SSO_KEY:
        return None
    return provider


class SsoStartView(PublicAuthAPIView):
    def get(self, request, slug):
        if _client_limited(request):
            return _to_login("sso_rate_limited")
        provider = _usable_provider(str(slug).strip().lower()[:48])
        if provider is None:
            return _to_login("sso_unavailable")  # Same answer for unknown projects: names can't be probed.
        try:
            flow_id, url = oidc.begin(provider)
        except oidc.SsoError as error:
            return _to_login(error.code)
        return _to_provider(flow_id, url)


class SsoLinkView(APIView):
    """Signed in with a password, prove the same person at the provider and link the two."""

    permission_classes = [IsAuthenticated, IsDashboardUser]

    def post(self, request):
        slug = request.data.get("workspace") if isinstance(request.data, dict) else None
        provider = _usable_provider(str(slug or "").strip().lower()[:48])
        if provider is None or not WorkspaceMembership.objects.filter(user=request.user, workspace=provider.workspace).exists():
            raise SsoRejected("sso_unavailable")
        try:
            flow_id, url = oidc.begin(provider, mode="link", user_id=request.user.pk)
        except oidc.SsoError as error:
            raise SsoRejected(error.code) from error
        response = Response({"redirect": url})
        response.set_cookie(FLOW_COOKIE, flow_id, max_age=oidc.FLOW_TTL, path=FLOW_COOKIE_PATH, httponly=True,
                            secure=not settings.DEBUG, samesite="Lax")
        return response


def _mapped_role(provider: IdentityProvider, groups: list[str]) -> str | None:
    matches = [item["role"] for item in provider.group_roles if item["group"] in groups]
    return max(matches, key=lambda role: ROLE_RANK[role]) if matches else None


def _refuse(provider, code: str, email: str = "") -> HttpResponseRedirect:
    audit.record("sso.sign_in_refused", workspace=provider.workspace if provider else None, target=provider,
                 target_type="identity_provider", summary={"code": code, "username_hash": audit.username_hash(email) if email else ""})
    logger.info("sso_sign_in_refused workspace=%s code=%s", provider.workspace_id if provider else "-", code)
    return _to_login(code)


@transaction.atomic
def _account(provider: IdentityProvider, identity: dict, flow: dict):
    """The user for this sign-in, created or linked as the rules allow; raises SsoError."""

    groups_role = _mapped_role(provider, identity["groups"])
    if groups_role is None and provider.only_mapped_groups:
        raise oidc.SsoError("sso_group_not_allowed")
    users = get_user_model().objects
    external = ExternalIdentity.objects.select_for_update().select_related("user").filter(provider=provider, subject=identity["sub"]).first()
    created = False
    if flow["mode"] == "link":
        user = users.filter(pk=flow["user_id"], is_active=True).first()
        if user is None:
            raise oidc.SsoError("sso_state_invalid")
        if external is not None and external.user_id != user.pk:
            raise oidc.SsoError("sso_already_linked")
        if external is None:
            if ExternalIdentity.objects.filter(provider=provider, user=user).exists():
                raise oidc.SsoError("sso_already_linked")
            external = ExternalIdentity.objects.create(provider=provider, user=user, subject=identity["sub"])
            audit.record("sso.linked", actor=user, workspace=provider.workspace, target=user, target_type="user",
                         summary={"issuer_host": urlsplit(provider.issuer).hostname})
    elif external is not None:
        user = external.user
        if not user.is_active:
            raise oidc.SsoError("sso_account_disabled")
    else:
        email = identity["email"]
        if users.filter(Q(username__iexact=email) | Q(email__iexact=email)).exists():
            raise oidc.SsoError("sso_link_required")  # Never attach to an existing account by email.
        user = users.create_user(username=email, email=email, first_name=identity["name"])
        user.set_unusable_password()
        user.save(update_fields=["password"])
        external = ExternalIdentity.objects.create(provider=provider, user=user, subject=identity["sub"])
        created = True
    external.email_at_sign_in = identity["email"]
    external.last_sign_in_at = timezone.now()
    external.save(update_fields=["email_at_sign_in", "last_sign_in_at"])
    membership = WorkspaceMembership.objects.select_for_update().filter(user=user, workspace=provider.workspace).first()
    if membership is None:
        membership = WorkspaceMembership.objects.create(user=user, workspace=provider.workspace, role=groups_role or provider.default_role)
    elif groups_role and membership.role != "owner" and membership.role != groups_role:
        membership.role = groups_role  # The provider's groups decide; an owner is never changed by a mapping.
        membership.save(update_fields=["role"])
    audit.record("sso.signed_in", actor=user, workspace=provider.workspace, target=user, target_type="user",
                 summary={"role": membership.role, "created": created})
    return user


class SsoCallbackView(PublicAuthAPIView):
    def get(self, request):
        if _client_limited(request):
            return _to_login("sso_rate_limited")
        try:
            flow = oidc.take_flow(request.COOKIES.get(FLOW_COOKIE))
        except oidc.SsoError as error:
            return _to_login(error.code)
        provider = IdentityProvider.objects.select_related("workspace").filter(pk=flow["provider"]).first()
        if provider is None or provider.workspace.plan != Workspace.Plan.ENTERPRISE:
            return _to_login("sso_unavailable")
        email = ""
        try:
            identity = oidc.finish(provider, flow, request.query_params)
            email = identity["email"]
            user = _account(provider, identity, flow)
        except oidc.SsoError as error:
            return _refuse(provider, error.code, email)
        target = "/ayarlar?sso_linked=1" if flow["mode"] == "link" else "/ana-sayfa"
        response = HttpResponseRedirect(f"{settings.PUBLIC_URL}{target}")
        response.delete_cookie(FLOW_COOKIE, path=FLOW_COOKIE_PATH)
        issue_session(response, user, sso_workspace=provider.workspace, sso_expires=timezone.now() + timedelta(hours=SSO_SESSION_HOURS))
        return response
