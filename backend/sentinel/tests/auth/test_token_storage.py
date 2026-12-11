from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from sentinel.auth.token_storage import purge_expired_tokens
from sentinel.tests.helpers import create_superuser


class RefreshTokenStorageTests(TestCase):
    password = "LocalPassword-123!"

    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.user = create_superuser(password=self.password)

    def csrf(self):
        self.client.get("/api/auth/csrf/")
        return self.client.cookies["csrftoken"].value

    def test_sessions_work_while_no_token_text_is_stored(self):
        login = self.client.post("/api/auth/login/", {"identifier": self.user.email, "password": self.password},
                                 HTTP_X_CSRFTOKEN=self.csrf())
        original = login.cookies["sentinel_refresh"].value
        refreshed = self.client.post("/api/auth/refresh/", {}, HTTP_X_CSRFTOKEN=self.csrf())
        rotated = refreshed.cookies["sentinel_refresh"].value
        self.client.post("/api/auth/logout/", {}, HTTP_X_CSRFTOKEN=self.csrf())

        self.assertEqual(refreshed.status_code, 200)
        self.assertTrue(OutstandingToken.objects.exists())
        self.assertFalse(OutstandingToken.objects.exclude(token="").exists())
        for token in (original, rotated):
            self.assertFalse(OutstandingToken.objects.filter(token__contains=token[-20:]).exists())
        # Revocation still works: the rotated-away and the logged-out tokens are blacklisted.
        self.assertEqual(BlacklistedToken.objects.count(), 2)
        self.client.cookies["sentinel_refresh"] = rotated
        self.assertEqual(self.client.post("/api/auth/refresh/", {}, HTTP_X_CSRFTOKEN=self.csrf()).status_code, 401)

    def test_expired_records_are_purged(self):
        now = timezone.now()
        OutstandingToken.objects.create(jti="old", token="x", expires_at=now - timedelta(minutes=1))
        OutstandingToken.objects.create(jti="live", token="y", expires_at=now + timedelta(hours=1))

        self.assertEqual(purge_expired_tokens(now), 1)
        self.assertEqual(list(OutstandingToken.objects.values_list("jti", flat=True)), ["live"])
