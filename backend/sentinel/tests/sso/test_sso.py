"""Single sign-on with OpenID Connect (spec oidc-single-sign-on), against a fake provider."""

import time
from datetime import timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import jwt
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.asymmetric import rsa
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from sentinel.auth import oidc
from sentinel.models import AuditEntry, ExternalIdentity, IdentityProvider, Workspace, WorkspaceMembership
from sentinel.tests.helpers import bearer_token
from sentinel.views.auth import _sso_refresh
from sentinel.workspaces.scope import demo_workspace

KEY = Fernet.generate_key().decode()
ISSUER = "https://login.example.com/tenant"
CLIENT_ID = "sentinel-client"
SIGNING_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PUBLIC_JWK = {**jwt.algorithms.RSAAlgorithm.to_jwk(SIGNING_KEY.public_key(), as_dict=True), "kid": "k1", "use": "sig", "alg": "RS256"}
DISCOVERY = {"issuer": ISSUER, "authorization_endpoint": f"{ISSUER}/authorize", "token_endpoint": f"{ISSUER}/token",
             "jwks_uri": f"{ISSUER}/keys", "code_challenge_methods_supported": ["S256"]}
ROLES = ("owner", "admin", "operator", "viewer")


class FakeProvider:
    """Answers discovery, JWKS and token requests; records what the token endpoint received."""

    def __init__(self):
        self.claims = {}
        self.key = SIGNING_KEY
        self.token_form = None

    def __call__(self, url, form=None):
        if url.endswith("/.well-known/openid-configuration"):
            return dict(DISCOVERY)
        if url == DISCOVERY["jwks_uri"]:
            return {"keys": [PUBLIC_JWK]}
        if url == DISCOVERY["token_endpoint"]:
            self.token_form = form
            now = int(time.time())
            claims = {"iss": ISSUER, "aud": CLIENT_ID, "sub": "person-1", "iat": now, "exp": now + 300,
                      "email": "ayse@acme.test", "email_verified": True, "name": "Ayşe", **self.claims}
            claims = {name: value for name, value in claims.items() if value is not None}
            return {"id_token": jwt.encode(claims, self.key, algorithm="RS256", headers={"kid": "k1"}), "access_token": "opaque"}
        raise AssertionError(url)


@override_settings(SSO_KEY=KEY, SSO_ALLOW_PRIVATE_ISSUER=True, PUBLIC_URL="https://sentinel.example")
class Fixtures(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        demo_workspace()
        self.acme = Workspace.objects.create(name="Acme", slug="acme", plan=Workspace.Plan.ENTERPRISE)
        self.users = {}
        for role in ROLES:
            user = get_user_model().objects.create_user(username=f"{role}@acme.test", email=f"{role}@acme.test", password="unused-Password-123")
            WorkspaceMembership.objects.create(user=user, workspace=self.acme, role=role)
            self.users[role] = user
        self.fake = FakeProvider()
        patcher = patch("sentinel.auth.oidc.http_json", self.fake)
        patcher.start()
        self.addCleanup(patcher.stop)

    def provider(self, **fields):
        values = {"issuer": ISSUER, "client_id": CLIENT_ID, "client_secret_encrypted": oidc.encrypt_secret("client-secret-value"), **fields}
        return IdentityProvider.objects.create(workspace=self.acme, **values)

    def call(self, method, path, user, data=None, slug="acme"):
        headers = {"HTTP_AUTHORIZATION": bearer_token(user), "HTTP_X_SENTINEL_WORKSPACE": slug}
        if method == "get":
            return self.client.get(path, **headers)
        return getattr(self.client, method)(path, data, format="json", **headers)

    def start(self, slug="acme"):
        response = self.client.get(f"/api/auth/v1/sso/{slug}/start/")
        self.assertEqual(response.status_code, 302)
        return response, parse_qs(urlsplit(response["Location"]).query)

    def round_trip(self, **claims):
        _, query = self.start()
        self.fake.claims = {"nonce": query["nonce"][0], **claims}
        return self.client.get("/api/auth/v1/sso/callback/", {"state": query["state"][0], "code": "auth-code"})

    def error_of(self, response):
        self.assertEqual(response.status_code, 302)
        return parse_qs(urlsplit(response["Location"]).query).get("sso_error", [None])[0]

    def refused_codes(self):
        return list(AuditEntry.objects.filter(action="sso.sign_in_refused").values_list("summary__code", flat=True))


class SettingsTests(Fixtures):
    body = {"issuer": ISSUER + "/", "client_id": CLIENT_ID, "client_secret": "client-secret-value", "default_role": "viewer"}

    def test_owner_saves_updates_and_removes_secret_never_returned(self):
        response = self.call("put", "/api/workspaces/v1/sso/", self.users["owner"], self.body)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertNotIn("client-secret-value", response.content.decode())
        self.assertTrue(response.json()["has_secret"])
        self.assertEqual(response.json()["issuer"], ISSUER)
        self.assertEqual(response.json()["redirect_uri"], "https://sentinel.example/api/auth/v1/sso/callback/")
        stored = IdentityProvider.objects.get(workspace=self.acme)
        self.assertNotIn("client-secret-value", stored.client_secret_encrypted)
        self.assertEqual(oidc.decrypt_secret(stored.client_secret_encrypted), "client-secret-value")
        update = {**self.body, "default_role": "operator"}
        del update["client_secret"]
        self.assertEqual(self.call("put", "/api/workspaces/v1/sso/", self.users["owner"], update).status_code, 200)
        stored.refresh_from_db()
        self.assertEqual((stored.default_role, oidc.decrypt_secret(stored.client_secret_encrypted)), ("operator", "client-secret-value"))
        self.assertEqual(self.call("delete", "/api/workspaces/v1/sso/", self.users["owner"]).status_code, 204)
        self.assertFalse(IdentityProvider.objects.exists())
        actions = list(AuditEntry.objects.filter(action__startswith="sso.").order_by("occurred_at").values_list("action", flat=True))
        self.assertEqual(actions, ["sso.configured", "sso.updated", "sso.removed"])
        for entry in AuditEntry.objects.filter(action__startswith="sso."):
            self.assertNotIn("secret", str(entry.summary))

    def test_other_roles_and_plans_refused_members_see_only_state(self):
        for role in ("admin", "operator", "viewer"):
            response = self.call("put", "/api/workspaces/v1/sso/", self.users[role], self.body)
            self.assertEqual(response.status_code, 403, role)
        self.provider(require_sso=False)
        self.assertEqual(self.call("get", "/api/workspaces/v1/sso/", self.users["viewer"]).json(), {"enabled": True, "require_sso": False})
        self.acme.plan = Workspace.Plan.PREMIUM
        self.acme.save()
        response = self.call("put", "/api/workspaces/v1/sso/", self.users["owner"], self.body)
        self.assertEqual(response.json()["error"]["code"], "sso_plan_required")

    @override_settings(SSO_ALLOW_PRIVATE_ISSUER=False)
    def test_issuer_must_be_public_https_and_match_discovery(self):
        for url in ("http://login.example.com", "https://127.0.0.1/x", "https://user:pw@login.example.com", "https://localhost/x"):
            with self.assertRaises(oidc.SsoError, msg=url):
                oidc.check_public_https(url)
        with override_settings(SSO_ALLOW_PRIVATE_ISSUER=True):
            mismatched = {**self.body, "issuer": "https://login.example.com/other"}
            response = self.call("put", "/api/workspaces/v1/sso/", self.users["owner"], mismatched)
            self.assertEqual(response.json()["error"]["code"], "sso_issuer_invalid")

    @override_settings(SSO_KEY="")
    def test_without_key_sso_cannot_be_configured(self):
        response = self.call("put", "/api/workspaces/v1/sso/", self.users["owner"], self.body)
        self.assertEqual((response.status_code, response.json()["error"]["code"]), (503, "sso_unavailable"))


class SignInTests(Fixtures):
    def test_round_trip_creates_account_and_session(self):
        self.provider()
        response = self.round_trip()
        self.assertEqual(response["Location"], "https://sentinel.example/ana-sayfa")
        self.assertIn("sentinel_refresh", response.cookies)
        self.assertEqual(self.fake.token_form["client_secret"], "client-secret-value")
        self.assertTrue(self.fake.token_form["code_verifier"])
        user = get_user_model().objects.get(username="ayse@acme.test")
        self.assertFalse(user.has_usable_password())
        self.assertEqual(WorkspaceMembership.objects.get(user=user, workspace=self.acme).role, "viewer")
        identity = ExternalIdentity.objects.get(user=user)
        self.assertEqual((identity.subject, identity.email_at_sign_in), ("person-1", "ayse@acme.test"))
        refreshed = self.client.post("/api/auth/refresh/")
        self.assertEqual(refreshed.status_code, 200)
        claims = jwt.decode(refreshed.json()["access"], options={"verify_signature": False})
        self.assertEqual((claims["auth_method"], claims["sso_workspace"]), ("sso", str(self.acme.pk)))

    def test_start_answers_alike_for_unknown_projects(self):
        self.assertEqual(self.error_of(self.client.get("/api/auth/v1/sso/nobody/start/")), "sso_unavailable")
        self.assertEqual(self.error_of(self.client.get("/api/auth/v1/sso/acme/start/")), "sso_unavailable")

    def test_each_failed_check_refuses_and_is_audited(self):
        self.provider()
        cases = {
            "nonce": ({"nonce": "wrong"}, "sso_token_invalid"),
            "audience": ({"aud": "someone-else"}, "sso_token_invalid"),
            "issuer": ({"iss": "https://evil.example"}, "sso_token_invalid"),
            "expired": ({"exp": int(time.time()) - 3600}, "sso_token_invalid"),
            "old": ({"iat": int(time.time()) - 3600}, "sso_token_invalid"),
            "azp": ({"azp": "another-client"}, "sso_token_invalid"),
            "unverified email": ({"email_verified": False}, "sso_email_missing"),
        }
        for name, (claims, code) in cases.items():
            _, query = self.start()
            self.fake.claims = {"nonce": query["nonce"][0], **claims}
            response = self.client.get("/api/auth/v1/sso/callback/", {"state": query["state"][0], "code": "c"})
            self.assertEqual(self.error_of(response), code, name)
        self.fake.claims = {}
        self.fake.key = OTHER_KEY
        _, query = self.start()
        self.fake.claims = {"nonce": query["nonce"][0]}
        self.assertEqual(self.error_of(self.client.get("/api/auth/v1/sso/callback/", {"state": query["state"][0], "code": "c"})), "sso_token_invalid")
        self.assertEqual(len(self.refused_codes()), len(cases) + 1)
        self.assertFalse(get_user_model().objects.filter(username="ayse@acme.test").exists())

    def test_state_is_checked_and_used_once(self):
        self.provider()
        _, query = self.start()
        self.fake.claims = {"nonce": query["nonce"][0]}
        self.assertEqual(self.error_of(self.client.get("/api/auth/v1/sso/callback/", {"state": "forged", "code": "c"})), "sso_state_invalid")
        # The flow was consumed by the failed attempt: the right state no longer works either.
        self.assertEqual(self.error_of(self.client.get("/api/auth/v1/sso/callback/", {"state": query["state"][0], "code": "c"})), "sso_state_invalid")
        self.client.cookies.clear()
        self.assertEqual(self.error_of(self.client.get("/api/auth/v1/sso/callback/", {"state": "x", "code": "c"})), "sso_state_invalid")

    def test_group_mapping_and_only_mapped_groups(self):
        self.provider(group_roles=[{"group": "sre", "role": "operator"}, {"group": "leads", "role": "admin"}], only_mapped_groups=True)
        self.assertEqual(self.error_of(self.round_trip(groups=["sales"])), "sso_group_not_allowed")
        self.round_trip(groups=["sre"])
        user = get_user_model().objects.get(username="ayse@acme.test")
        self.assertEqual(WorkspaceMembership.objects.get(user=user, workspace=self.acme).role, "operator")
        self.round_trip(groups=["sre", "leads"])
        self.assertEqual(WorkspaceMembership.objects.get(user=user, workspace=self.acme).role, "admin")

    def test_mapping_never_demotes_an_owner(self):
        provider = self.provider(group_roles=[{"group": "sre", "role": "viewer"}])
        owner = self.users["owner"]
        ExternalIdentity.objects.create(provider=provider, user=owner, subject="person-1")
        self.round_trip(groups=["sre"], email="owner@acme.test")
        self.assertEqual(WorkspaceMembership.objects.get(user=owner, workspace=self.acme).role, "owner")

    def test_existing_email_needs_linking_then_link_works(self):
        self.provider()
        response = self.round_trip(email="viewer@acme.test")
        self.assertEqual(self.error_of(response), "sso_link_required")
        self.assertFalse(ExternalIdentity.objects.exists())
        viewer = self.users["viewer"]
        started = self.call("post", "/api/auth/v1/sso/link/", viewer, {"workspace": "acme"})
        self.assertEqual(started.status_code, 200, started.content)
        query = parse_qs(urlsplit(started.json()["redirect"]).query)
        self.fake.claims = {"nonce": query["nonce"][0], "email": "viewer@acme.test"}
        self.client.credentials()
        linked = self.client.get("/api/auth/v1/sso/callback/", {"state": query["state"][0], "code": "c"})
        self.assertEqual(linked["Location"], "https://sentinel.example/ayarlar?sso_linked=1")
        self.assertEqual(ExternalIdentity.objects.get(subject="person-1").user, viewer)
        self.assertTrue(AuditEntry.objects.filter(action="sso.linked").exists())
        # Now the plain sign-in reaches the linked account.
        self.assertEqual(self.round_trip(email="viewer@acme.test")["Location"], "https://sentinel.example/ana-sayfa")

    def test_only_subject_email_and_time_are_stored(self):
        self.provider(group_roles=[{"group": "sre", "role": "operator"}])
        self.round_trip(groups=["sre"])
        identity = ExternalIdentity.objects.get()
        stored = {field.name for field in ExternalIdentity._meta.fields}
        self.assertEqual(stored, {"id", "provider", "user", "subject", "email_at_sign_in", "last_sign_in_at", "created_at"})
        self.assertIsNotNone(identity.last_sign_in_at)
        for entry in AuditEntry.objects.all():
            self.assertNotIn("person-1", str(entry.summary))
            self.assertNotIn("sre", str(entry.summary))


class SessionTests(Fixtures):
    def sso_access(self, user, expires=None):
        expires = expires or int((timezone.now() + timedelta(hours=8)).timestamp())
        return f"Bearer {_sso_refresh(user, sso_workspace=str(self.acme.pk), sso_expires=expires).access_token}"

    def test_refresh_stops_after_eight_hours(self):
        self.provider()
        past = int(time.time()) - 10
        self.client.cookies["sentinel_refresh"] = str(_sso_refresh(self.users["viewer"], sso_workspace=str(self.acme.pk), sso_expires=past))
        self.assertEqual(self.client.post("/api/auth/refresh/").status_code, 401)
        soon = int(time.time()) + 3600
        self.client.cookies["sentinel_refresh"] = str(_sso_refresh(self.users["viewer"], sso_workspace=str(self.acme.pk), sso_expires=soon))
        response = self.client.post("/api/auth/refresh/")
        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(int(response.cookies["sentinel_refresh"]["max-age"]), 3600)

    def test_refresh_stops_when_the_provider_is_removed(self):
        self.provider().delete()
        soon = int(time.time()) + 3600
        self.client.cookies["sentinel_refresh"] = str(_sso_refresh(self.users["viewer"], sso_workspace=str(self.acme.pk), sso_expires=soon))
        self.assertEqual(self.client.post("/api/auth/refresh/").status_code, 401)

    def test_require_sso_blocks_password_sessions_except_break_glass(self):
        self.provider(require_sso=True, break_glass_user=self.users["owner"])
        path = "/api/notifications/v1/inbox/unread-count/"
        self.assertEqual(self.call("get", path, self.users["viewer"]).status_code, 404)
        self.assertEqual(self.call("get", path, self.users["owner"]).status_code, 200)
        response = self.client.get(path, HTTP_AUTHORIZATION=self.sso_access(self.users["viewer"]), HTTP_X_SENTINEL_WORKSPACE="acme")
        self.assertEqual(response.status_code, 200)

    def test_turning_on_require_sso_records_the_break_glass_owner(self):
        body = {"issuer": ISSUER, "client_id": CLIENT_ID, "client_secret": "s", "require_sso": True}
        self.assertEqual(self.call("put", "/api/workspaces/v1/sso/", self.users["owner"], body).status_code, 200)
        self.assertEqual(IdentityProvider.objects.get().break_glass_user, self.users["owner"])
        self.assertEqual(self.call("get", "/api/notifications/v1/inbox/unread-count/", self.users["owner"]).status_code, 200)
