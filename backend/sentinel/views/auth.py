import hashlib
import logging

from django.contrib.auth import authenticate
from django.contrib.auth import get_user_model
from django.conf import settings
from django.core.cache import cache
from django.middleware.csrf import get_token
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.utils.decorators import method_decorator
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils.text import slugify
from rest_framework.exceptions import APIException, Throttled

from .. import audit
from ..auth.permissions import dashboard_role
from ..models import Workspace, WorkspaceMembership

SIGNUP_LIMIT_PER_HOUR = 5

logger = logging.getLogger(__name__)


class LoginSerializer(serializers.Serializer):
    identifier = serializers.CharField(max_length=254, trim_whitespace=True)
    password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)


class PublicAuthAPIView(APIView):
    """Public endpoints that still return a standards-compliant 401 challenge."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get_authenticate_header(self, request):
        return "Bearer"


def _limit_key(request, identifier):
    value = f"{request.META.get('REMOTE_ADDR', '')}:{identifier.lower()}"
    return f"login-limit:{hashlib.sha256(value.encode()).hexdigest()}"


def _assert_same_site(request):
    """Reject explicitly cross-site unsafe requests before handling cookies."""
    if request.headers.get("Sec-Fetch-Site") == "cross-site":
        raise PermissionDenied("authentication_required")
    origin = request.headers.get("Origin")
    if origin and origin not in {"http://localhost:5174", "http://127.0.0.1:5174"}:
        raise PermissionDenied("authentication_required")


def _set_refresh_cookie(response, refresh):
    response.set_cookie(
        "sentinel_refresh",
        str(refresh),
        httponly=True,
        secure=not settings.DEBUG,
        samesite="Lax",
        path="/api/auth/",
        max_age=86400,
    )
    response["Cache-Control"] = "no-store"
    return response


def _session_payload(user, access_token):
    return {"access": str(access_token), "user": {"username": user.get_username(), "role": dashboard_role(user)}}


class CsrfView(PublicAuthAPIView):

    @method_decorator(ensure_csrf_cookie)
    def get(self, request):
        response = Response({"csrfToken": get_token(request)})
        response["Cache-Control"] = "no-store"
        return response


@method_decorator(csrf_protect, name="dispatch")
class LoginView(PublicAuthAPIView):

    def post(self, request):
        _assert_same_site(request)
        serializer = LoginSerializer(data=request.data)
        if not serializer.is_valid():
            raise AuthenticationFailed("invalid_credentials")
        identifier = serializer.validated_data["identifier"]
        key = _limit_key(request, identifier)
        if cache.get(key, 0) >= 5:
            raise AuthenticationFailed("invalid_credentials")
        user = authenticate(request, identifier=identifier, password=serializer.validated_data["password"])
        if dashboard_role(user) is None:
            cache.set(key, cache.get(key, 0) + 1, timeout=900)
            audit.record("account.sign_in_failed", summary={"username_hash": audit.username_hash(identifier)})
            raise AuthenticationFailed("invalid_credentials")
        cache.delete(key)
        audit.record("account.signed_in", actor=user, target=user, target_type="user")
        refresh = RefreshToken.for_user(user)
        return _set_refresh_cookie(Response(_session_payload(user, refresh.access_token)), refresh)


@method_decorator(csrf_protect, name="dispatch")
class RefreshView(PublicAuthAPIView):

    def post(self, request):
        _assert_same_site(request)
        value = request.COOKIES.get("sentinel_refresh")
        if not value:
            raise AuthenticationFailed("authentication_required")
        try:
            refresh = RefreshToken(value)
            refresh.blacklist()
            user = get_user_model().objects.get(pk=refresh["user_id"])
            if dashboard_role(user) is None:
                raise PermissionDenied("authentication_required")
            next_refresh = RefreshToken.for_user(user)
        except Exception as error:
            raise AuthenticationFailed("authentication_required") from error
        return _set_refresh_cookie(Response(_session_payload(user, next_refresh.access_token)), next_refresh)


@method_decorator(csrf_protect, name="dispatch")
class LogoutView(PublicAuthAPIView):

    def post(self, request):
        _assert_same_site(request)
        value = request.COOKIES.get("sentinel_refresh")
        if value:
            try:
                token = RefreshToken(value)
                token.blacklist()
            except Exception:
                pass
            else:
                user = get_user_model().objects.filter(pk=token["user_id"]).first()
                if user is not None:
                    audit.record("account.signed_out", actor=user, target=user, target_type="user")
        response = Response(status=204)
        response.delete_cookie("sentinel_refresh", path="/api/auth/")
        response["Cache-Control"] = "no-store"
        return response


class SignupRejected(APIException):
    status_code = 400
    default_detail = "signup_invalid"
    default_code = "signup_invalid"


class SignupSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=96, trim_whitespace=True)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)
    workspace_name = serializers.CharField(max_length=96, trim_whitespace=True)


def _unique_workspace_slug(name: str) -> str:
    base = (slugify(name) or "workspace")[:40].strip("-") or "workspace"
    if base == "demo":
        base = "demo-workspace"
    slug, suffix = base, 2
    while Workspace.objects.filter(slug=slug).exists():
        slug, suffix = f"{base}-{suffix}", suffix + 1
    return slug


def _signup_limit_key(request) -> str:
    address = request.META.get("REMOTE_ADDR", "")
    return f"signup-limit:{hashlib.sha256(address.encode()).hexdigest()}"


@method_decorator(csrf_protect, name="dispatch")
class SignupView(PublicAuthAPIView):
    """Self-service account: an active user, a free workspace and an owner membership.

    There is no email verification in v1; attempts are limited per client address.
    """

    def post(self, request):
        _assert_same_site(request)
        key = _signup_limit_key(request)
        if cache.get(key, 0) >= SIGNUP_LIMIT_PER_HOUR:
            raise Throttled(detail="signup_throttled")
        cache.set(key, cache.get(key, 0) + 1, timeout=3600)

        serializer = SignupSerializer(data=request.data)
        if not serializer.is_valid():
            raise SignupRejected("signup_email_invalid" if "email" in serializer.errors else "signup_fields_invalid")
        data = serializer.validated_data
        email = data["email"].strip().lower()
        user_model = get_user_model()
        if user_model.objects.filter(email__iexact=email).exists() or user_model.objects.filter(username__iexact=email).exists():
            raise SignupRejected("signup_email_taken")
        candidate = user_model(username=email, email=email, first_name=data["name"][:150])
        try:
            validate_password(data["password"], user=candidate)
        except DjangoValidationError as error:
            raise SignupRejected("signup_password_weak") from error
        try:
            with transaction.atomic():
                candidate.set_password(data["password"])
                candidate.save()
                workspace = Workspace.objects.create(
                    name=data["workspace_name"], slug=_unique_workspace_slug(data["workspace_name"]),
                    plan=Workspace.Plan.FREE,
                )
                WorkspaceMembership.objects.create(user=candidate, workspace=workspace, role=WorkspaceMembership.Role.OWNER)
                audit.record("account.signed_up", actor=candidate, target=candidate, target_type="user")
                audit.record("workspace.created", actor=candidate, workspace=workspace, target=workspace,
                             summary={"name": workspace.name, "plan": workspace.plan})
        except IntegrityError as error:
            raise SignupRejected("signup_email_taken") from error
        logger.info("workspace_signup workspace=%s user=%s", workspace.slug, candidate.pk)
        refresh = RefreshToken.for_user(candidate)
        response = Response(_session_payload(candidate, refresh.access_token), status=201)
        return _set_refresh_cookie(response, refresh)
