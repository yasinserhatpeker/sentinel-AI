"""Incident notifications: channels, delivery, inbox and settings (spec incident-notifications)."""

import json
import urllib.error
from datetime import timedelta
from email.message import Message
from unittest.mock import patch

from cryptography.fernet import Fernet
from django.contrib.auth import get_user_model
from django.db import transaction
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from sentinel.incidents.correlation import transition_incident
from sentinel.models import (
    CHANNEL_LIMIT,
    AuditEntry,
    Incident,
    NotificationChannel,
    NotificationDelivery,
    NotificationPreference,
    UserNotification,
    Workspace,
    WorkspaceMembership,
)
from sentinel.notifications import channels as rules
from sentinel.notifications import dispatch
from sentinel.notifications.messages import IncidentSummary, slack_body, teams_body
from sentinel.tests.helpers import bearer_token
from sentinel.workspaces.scope import demo_workspace, use_workspace

KEY = Fernet.generate_key().decode()
SLACK_URL = "https://hooks.slack.com/services/T000/B000/abcdefghijklmnop"
TEAMS_URL = "https://prod-01.westeurope.logic.azure.com:443/workflows/abc/triggers/manual/paths/invoke?sig=secretvalue"
ROLES = ("owner", "admin", "operator", "viewer")


def http_error(code: int, retry_after: str | None = None):
    headers = Message()
    if retry_after is not None:
        headers["Retry-After"] = retry_after
    return urllib.error.HTTPError("https://hooks.slack.com/x", code, "error", headers, None)


@override_settings(NOTIFICATION_KEY=KEY, NOTIFICATIONS_ENABLED=True, PUBLIC_URL="https://sentinel.example")
class Fixtures(TestCase):
    def setUp(self):
        self.client = APIClient()
        demo_workspace()
        self.acme = Workspace.objects.create(name="Acme", slug="acme")
        self.other = Workspace.objects.create(name="Other", slug="other")
        self.users = {}
        for role in ROLES:
            user = get_user_model().objects.create_user(username=f"{role}@acme.test", password="unused-Password-123")
            WorkspaceMembership.objects.create(user=user, workspace=self.acme, role=role)
            self.users[role] = user
        self.outsider = get_user_model().objects.create_user(username="out@other.test", password="unused-Password-123")
        WorkspaceMembership.objects.create(user=self.outsider, workspace=self.other, role="owner")
        now = timezone.now()
        with use_workspace(self.acme):
            self.incident = Incident.objects.create(environment="production", root_service="checkout-api", severity="warning",
                                                    started_at=now - timedelta(minutes=10), last_seen_at=now - timedelta(minutes=5))

    def call(self, method, path, user, slug="acme", data=None):
        headers = {"HTTP_AUTHORIZATION": bearer_token(user), "HTTP_X_SENTINEL_WORKSPACE": slug}
        if method == "get":
            return self.client.get(path, data or {}, **headers)
        return getattr(self.client, method)(path, data, format="json", **headers)

    def channel(self, kind="slack", url=SLACK_URL, **fields):
        values = {"events": ["incident.opened", "incident.severity_raised", "incident.resolved"], "min_severity": "warning", **fields}
        return NotificationChannel.objects.create(workspace=self.acme, kind=kind, name=f"{kind} ops", url_encrypted=rules.encrypt_url(url),
                                                  url_hint=rules.url_hint(url), **values)


class UrlRuleTests(TestCase):
    def test_provider_hosts_over_https_only(self):
        self.assertEqual(rules.validate_url("slack", SLACK_URL), SLACK_URL)
        self.assertEqual(rules.validate_url("teams", TEAMS_URL), TEAMS_URL)
        self.assertTrue(rules.validate_url("teams", "https://acme.webhook.office.com/webhookb2/x"))
        self.assertTrue(rules.validate_url("teams", "https://default1.environment.api.powerplatform.com:443/powerautomate/x"))
        for kind, url in (
            ("slack", "http://hooks.slack.com/services/T/B/x"),
            ("slack", "https://hooks.slack.com.evil.test/services/T/B/x"),
            ("slack", "https://hooks.slack.com/api/other"),
            ("slack", "https://user:pass@hooks.slack.com/services/T/B/x"),
            ("slack", "https://hooks.slack.com:8443/services/T/B/x"),
            ("slack", TEAMS_URL),
            ("teams", "https://webhook.office.com.evil.test/x"),
            ("teams", "https://169.254.169.254/latest/meta-data"),
            ("teams", "https://localhost/x"),
            ("teams", " " + TEAMS_URL),
            ("teams", "https://x.logic.azure.com/" + "a" * 2100),
        ):
            with self.subTest(url=url):
                with self.assertRaises(rules.ChannelInvalid):
                    rules.validate_url(kind, url)

    def test_hint_cannot_post(self):
        self.assertEqual(rules.url_hint(SLACK_URL), "hooks.slack.com/…mnop")

    @override_settings(NOTIFICATION_KEY="")
    def test_no_key_no_storage(self):
        with self.assertRaises(rules.NotificationsUnavailable):
            rules.encrypt_url(SLACK_URL)


class ChannelApiTests(Fixtures):
    def test_owner_adds_a_channel_and_the_url_never_comes_back(self):
        response = self.call("post", "/api/notifications/v1/channels/", self.users["owner"],
                             data={"kind": "slack", "name": "#ops", "url": SLACK_URL, "events": ["incident.opened"], "language": "en"})
        self.assertEqual(response.status_code, 201, response.content)
        body = response.json()
        self.assertNotIn(SLACK_URL, json.dumps(body))
        self.assertEqual((body["url_hint"], body["events"], body["min_severity"], body["language"]), ("hooks.slack.com/…mnop", ["incident.opened"], "warning", "en"))
        stored = NotificationChannel.objects.get(pk=body["id"])
        self.assertNotIn("hooks.slack.com", stored.url_encrypted)
        self.assertEqual(rules.decrypt_url(stored.url_encrypted), SLACK_URL)
        for role in ROLES:
            listed = self.call("get", "/api/notifications/v1/channels/", self.users[role]).json()["results"]
            self.assertEqual([item["id"] for item in listed], [body["id"]])
            self.assertNotIn(SLACK_URL, json.dumps(listed))
        entry = AuditEntry.objects.get(action="notification.channel_created")
        self.assertNotIn("slack.com", json.dumps(entry.summary))
        self.assertNotIn("mnop", json.dumps(entry.summary))

    def test_operators_and_viewers_cannot_change_channels(self):
        channel = self.channel()
        for role in ("operator", "viewer"):
            for method, path, data in (
                ("post", "/api/notifications/v1/channels/", {"kind": "slack", "name": "x", "url": SLACK_URL}),
                ("patch", f"/api/notifications/v1/channels/{channel.pk}/", {"enabled": False}),
                ("delete", f"/api/notifications/v1/channels/{channel.pk}/", None),
                ("post", f"/api/notifications/v1/channels/{channel.pk}/test/", {}),
            ):
                with self.subTest(role=role, method=method, path=path):
                    self.assertEqual(self.call(method, path, self.users[role], data=data).status_code, 403)
        self.assertTrue(NotificationChannel.objects.get(pk=channel.pk).enabled)

    def test_bad_input_is_refused_with_a_code(self):
        for data, code in (
            ({"kind": "slack", "name": "x", "url": "https://example.test/hook"}, "notification_url_invalid"),
            ({"kind": "email", "name": "x", "url": SLACK_URL}, "notification_kind_invalid"),
            ({"kind": "slack", "name": "", "url": SLACK_URL}, "notification_name_invalid"),
            ({"kind": "slack", "name": "x", "url": SLACK_URL, "events": ["incident.deleted"]}, "notification_events_invalid"),
            ({"kind": "slack", "name": "x", "url": SLACK_URL, "min_severity": "normal"}, "notification_severity_invalid"),
            ({"kind": "slack", "name": "x", "url": SLACK_URL, "language": "de"}, "notification_language_invalid"),
        ):
            with self.subTest(code=code):
                response = self.call("post", "/api/notifications/v1/channels/", self.users["admin"], data=data)
                self.assertEqual((response.status_code, response.json()["error"]["code"]), (400, code))

    def test_limit_and_missing_key(self):
        for _ in range(CHANNEL_LIMIT):
            self.channel()
        response = self.call("post", "/api/notifications/v1/channels/", self.users["owner"], data={"kind": "slack", "name": "x", "url": SLACK_URL})
        self.assertEqual(response.json()["error"]["code"], "notification_channel_limit")
        NotificationChannel.objects.all().delete()
        with override_settings(NOTIFICATION_KEY=""):
            response = self.call("post", "/api/notifications/v1/channels/", self.users["owner"], data={"kind": "slack", "name": "x", "url": SLACK_URL})
        self.assertEqual((response.status_code, response.json()["error"]["code"]), (503, "notifications_unavailable"))

    def test_edit_delete_and_scope(self):
        channel = self.channel()
        response = self.call("patch", f"/api/notifications/v1/channels/{channel.pk}/", self.users["admin"],
                             data={"enabled": False, "min_severity": "critical", "url": "https://hooks.slack.com/services/T/B/newsecretzzzz"})
        self.assertEqual((response.json()["enabled"], response.json()["min_severity"], response.json()["url_hint"]), (False, "critical", "hooks.slack.com/…zzzz"))
        self.assertEqual(self.call("patch", f"/api/notifications/v1/channels/{channel.pk}/", self.users["admin"], data={"kind": "teams"}).status_code, 400)
        self.assertEqual(self.call("delete", f"/api/notifications/v1/channels/{channel.pk}/", self.outsider, slug="other").status_code, 404)
        self.assertEqual(self.call("get", "/api/notifications/v1/channels/", self.outsider, slug="other").json()["results"], [])
        self.assertEqual(self.call("delete", f"/api/notifications/v1/channels/{channel.pk}/", self.users["owner"]).status_code, 204)
        self.assertEqual(set(AuditEntry.objects.values_list("action", flat=True)),
                         {"notification.channel_updated", "notification.channel_deleted"})

    def test_test_message(self):
        channel = self.channel(kind="teams", url=TEAMS_URL)
        with patch.object(dispatch, "post") as post:
            response = self.call("post", f"/api/notifications/v1/channels/{channel.pk}/test/", self.users["owner"], data={})
        self.assertEqual(response.json(), {"status": "sent", "error_code": ""})
        url, body = post.call_args.args
        self.assertEqual(url, TEAMS_URL)
        self.assertEqual(body["type"], "message")
        with patch.object(dispatch, "post", side_effect=dispatch.DeliveryError("http_404", retry=False)):
            response = self.call("post", f"/api/notifications/v1/channels/{channel.pk}/test/", self.users["owner"], data={})
        self.assertEqual(response.json(), {"status": "failed", "error_code": "http_404"})
        with override_settings(NOTIFICATIONS_ENABLED=False), patch.object(dispatch, "post") as post:
            response = self.call("post", f"/api/notifications/v1/channels/{channel.pk}/test/", self.users["owner"], data={})
            post.assert_not_called()
        self.assertEqual(response.json()["error_code"], "notifications_disabled")
        self.assertEqual(AuditEntry.objects.filter(action="notification.channel_tested").count(), 3)


class FanOutTests(Fixtures):
    def test_inbox_and_deliveries_once_per_incident_event_and_severity(self):
        slack = self.channel()
        self.channel(kind="teams", url=TEAMS_URL, min_severity="critical")
        NotificationPreference.objects.create(workspace=self.acme, user=self.users["viewer"], in_app_enabled=False,
                                              events=["incident.opened"], min_severity="warning")
        NotificationPreference.objects.create(workspace=self.acme, user=self.users["operator"], in_app_enabled=True,
                                              events=["incident.resolved"], min_severity="warning")
        deliveries = dispatch.fan_out(str(self.incident.pk), "incident.opened", "warning")
        self.assertEqual(NotificationDelivery.objects.get(pk=deliveries[0]).channel, slack)
        self.assertEqual(len(deliveries), 1, "the Teams channel wants critical only")
        self.assertEqual(set(UserNotification.objects.values_list("user__username", flat=True)), {"owner@acme.test", "admin@acme.test"})
        self.assertEqual(dispatch.fan_out(str(self.incident.pk), "incident.opened", "warning"), [])
        self.assertEqual(UserNotification.objects.count(), 2)
        raised = dispatch.fan_out(str(self.incident.pk), "incident.severity_raised", "critical")
        self.assertEqual(len(raised), 2)
        self.assertFalse(UserNotification.objects.filter(user=self.outsider).exists())

    def test_resolution_only_where_the_opening_was_sent(self):
        told, untold = self.channel(), self.channel(kind="teams", url=TEAMS_URL)
        NotificationDelivery.objects.create(workspace=self.acme, channel=told, incident_id=self.incident.pk, event="incident.opened",
                                            severity="warning", status=NotificationDelivery.Status.SENT)
        NotificationDelivery.objects.create(workspace=self.acme, channel=untold, incident_id=self.incident.pk, event="incident.opened",
                                            severity="warning", status=NotificationDelivery.Status.FAILED)
        deliveries = dispatch.fan_out(str(self.incident.pk), "incident.resolved", "warning")
        self.assertEqual([NotificationDelivery.objects.get(pk=item).channel_id for item in deliveries], [told.pk])

    def test_kill_switch_stops_messages_not_the_inbox(self):
        self.channel()
        with override_settings(NOTIFICATIONS_ENABLED=False):
            self.assertEqual(dispatch.fan_out(str(self.incident.pk), "incident.opened", "warning"), [])
        self.assertEqual(NotificationDelivery.objects.count(), 0)
        self.assertEqual(UserNotification.objects.count(), 4)

    def test_demo_inbox_reaches_the_superuser(self):
        superuser = get_user_model().objects.create_superuser(username="root@example.test", password="unused-Password-123")
        with use_workspace(demo_workspace()):
            incident = Incident.objects.create(environment="local", root_service="api", severity="critical",
                                               started_at=timezone.now(), last_seen_at=timezone.now())
        dispatch.fan_out(str(incident.pk), "incident.opened", "critical")
        self.assertEqual(list(UserNotification.objects.values_list("user", flat=True)), [superuser.pk])


class DeliveryTests(Fixtures):
    def delivery(self, **fields):
        channel = self.channel(**fields)
        return NotificationDelivery.objects.create(workspace=self.acme, channel=channel, incident_id=self.incident.pk,
                                                   event="incident.opened", severity="warning")

    def test_success(self):
        row = self.delivery()
        with patch.object(dispatch, "post") as post:
            self.assertIsNone(dispatch.deliver(str(row.pk), 0))
        row.refresh_from_db()
        self.assertEqual((row.status, row.attempts, row.error_code), ("sent", 1, ""))
        self.assertEqual(post.call_args.args[0], SLACK_URL)
        with patch.object(dispatch, "post") as post:
            self.assertIsNone(dispatch.deliver(str(row.pk), 0))
            post.assert_not_called()

    def test_server_errors_back_off_then_fail(self):
        row = self.delivery()
        delays = []
        with patch.object(dispatch, "post", side_effect=dispatch.DeliveryError("http_503", retry=True)):
            for attempt in range(4):
                delays.append(dispatch.deliver(str(row.pk), attempt))
        row.refresh_from_db()
        self.assertEqual(delays, [30, 120, 600, None])
        self.assertEqual((row.status, row.error_code, row.attempts), ("failed", "http_503", 4))

    def test_client_error_is_final_and_retry_after_is_honoured(self):
        row = self.delivery()
        with patch.object(dispatch, "post", side_effect=dispatch.DeliveryError("http_404", retry=False)):
            self.assertIsNone(dispatch.deliver(str(row.pk), 0))
        row.refresh_from_db()
        self.assertEqual(row.status, "failed")
        with patch("sentinel.notifications.dispatch._opener.open", side_effect=http_error(429, "45")):
            with self.assertRaises(dispatch.DeliveryError) as caught:
                dispatch.post(SLACK_URL, {})
        self.assertEqual((caught.exception.code, caught.exception.retry, caught.exception.retry_after), ("http_429", True, 45))
        with patch("sentinel.notifications.dispatch._opener.open", side_effect=http_error(410)):
            with self.assertRaises(dispatch.DeliveryError) as caught:
                dispatch.post(SLACK_URL, {})
        self.assertFalse(caught.exception.retry)

    def test_redirects_are_not_followed(self):
        handler = dispatch._NoRedirect()
        self.assertIsNone(handler.redirect_request(None, None, 302, "Found", {}, "https://evil.test/"))


class MessageTests(TestCase):
    def summary(self, services=("payments-api", "checkout-api")):
        now = timezone.now()
        return IncidentSummary(incident_id="abc", workspace_name="Acme", root_service="checkout-api", services=tuple(services),
                               severity="critical", started_at=now, resolved_at=now)

    @override_settings(PUBLIC_URL="https://sentinel.example")
    def test_fixed_fields_and_a_link(self):
        slack = slack_body(self.summary(), "incident.opened", "tr")
        self.assertEqual(slack["text"], "checkout-api servisinde yeni olay")
        self.assertEqual(slack["blocks"][2]["elements"][0]["url"], "https://sentinel.example/olaylar/abc")
        self.assertTrue(all(field["type"] == "plain_text" for field in slack["blocks"][1]["fields"]))
        teams = teams_body(self.summary(), "incident.resolved", "en")
        card = teams["attachments"][0]["content"]
        self.assertEqual(card["body"][0]["text"], "Incident on checkout-api resolved")
        self.assertEqual([fact["title"] for fact in card["body"][1]["facts"]], ["Project", "Severity", "Affected services", "Started", "Resolved"])
        self.assertEqual(card["actions"][0]["url"], "https://sentinel.example/olaylar/abc")

    def test_long_service_lists_are_capped(self):
        body = slack_body(self.summary([f"svc-{index:02d}" for index in range(14)]), "incident.opened", "en")
        services = body["blocks"][1]["fields"][2]["text"]
        self.assertIn("svc-09", services)
        self.assertNotIn("svc-10", services)
        self.assertIn("and 4 more", services)


class EmitTests(Fixtures):
    def test_resolution_is_sent_after_commit_only(self):
        with patch("sentinel.tasks.fan_out_incident_event.delay") as delay:
            with self.captureOnCommitCallbacks(execute=True), use_workspace(self.acme):
                transition_incident(self.incident, Incident.Status.RESOLVED, "owner@acme.test")
        delay.assert_called_once_with(str(self.incident.pk), "incident.resolved", "warning")

        with patch("sentinel.tasks.fan_out_incident_event.delay") as delay:
            with self.captureOnCommitCallbacks(execute=True) as callbacks:
                try:
                    with transaction.atomic():
                        dispatch.emit(self.incident, "incident.opened")
                        raise RuntimeError("rolled back")
                except RuntimeError:
                    pass
        self.assertEqual(callbacks, [])
        delay.assert_not_called()

    def test_investigating_sends_nothing(self):
        with patch("sentinel.tasks.fan_out_incident_event.delay") as delay:
            with self.captureOnCommitCallbacks(execute=True), use_workspace(self.acme):
                transition_incident(self.incident, Incident.Status.INVESTIGATING, "owner@acme.test")
        delay.assert_not_called()


class InboxApiTests(Fixtures):
    def setUp(self):
        super().setUp()
        dispatch.fan_out(str(self.incident.pk), "incident.opened", "warning")
        dispatch.fan_out(str(self.incident.pk), "incident.severity_raised", "critical")

    def test_own_entries_count_and_read(self):
        owner, admin = self.users["owner"], self.users["admin"]
        listed = self.call("get", "/api/notifications/v1/inbox/", owner).json()
        self.assertEqual([item["event"] for item in listed["results"]], ["incident.severity_raised", "incident.opened"])
        self.assertEqual(listed["results"][0]["root_service"], "checkout-api")
        self.assertEqual(self.call("get", "/api/notifications/v1/inbox/unread-count/", owner).json(), {"count": 2})
        admin_entry = UserNotification.objects.filter(user=admin).first()
        marked = self.call("post", "/api/notifications/v1/inbox/read/", owner, data={"ids": [listed["results"][0]["id"], str(admin_entry.pk)]})
        self.assertEqual(marked.json(), {"marked": 1})
        self.assertIsNone(UserNotification.objects.get(pk=admin_entry.pk).read_at)
        self.assertEqual(self.call("get", "/api/notifications/v1/inbox/", owner, data={"unread": "1"}).json()["results"][0]["event"], "incident.opened")
        self.assertEqual(self.call("post", "/api/notifications/v1/inbox/read/", owner, data={"all": True}).json(), {"marked": 1})
        self.assertEqual(self.call("get", "/api/notifications/v1/inbox/unread-count/", owner).json(), {"count": 0})
        self.assertEqual(self.call("get", "/api/notifications/v1/inbox/unread-count/", admin).json(), {"count": 2})
        self.assertEqual(self.call("get", "/api/notifications/v1/inbox/", self.outsider, slug="other").json()["results"], [])
        bad = self.call("post", "/api/notifications/v1/inbox/read/", owner, data={"ids": ["not-a-uuid"]})
        self.assertEqual(bad.json()["error"]["code"], "notification_ids_invalid")

    def test_personal_settings(self):
        viewer = self.users["viewer"]
        self.assertEqual(self.call("get", "/api/notifications/v1/preferences/", viewer).json(),
                         {"in_app_enabled": True, "events": ["incident.opened", "incident.severity_raised", "incident.resolved"], "min_severity": "warning"})
        saved = self.call("put", "/api/notifications/v1/preferences/", viewer,
                          data={"in_app_enabled": True, "events": ["incident.resolved", "incident.opened"], "min_severity": "critical"})
        self.assertEqual(saved.json()["events"], ["incident.opened", "incident.resolved"])
        self.assertFalse(NotificationPreference.objects.filter(user=self.users["owner"]).exists())
        bad = self.call("put", "/api/notifications/v1/preferences/", viewer, data={"in_app_enabled": "yes", "events": [], "min_severity": "x"})
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(AuditEntry.objects.count(), 0)

    def test_removed_member_loses_their_inbox_and_settings(self):
        viewer = self.users["viewer"]
        NotificationPreference.objects.create(workspace=self.acme, user=viewer, events=["incident.opened"])
        membership = WorkspaceMembership.objects.get(user=viewer, workspace=self.acme)
        self.assertEqual(self.call("delete", f"/api/workspaces/v1/members/{membership.pk}/", self.users["owner"]).status_code, 204)
        self.assertFalse(UserNotification.objects.filter(user=viewer).exists())
        self.assertFalse(NotificationPreference.objects.filter(user=viewer).exists())

    def test_purge_after_ninety_days(self):
        UserNotification.objects.update(created_at=timezone.now() - timedelta(days=91))
        self.assertEqual(dispatch.purge_old(), (0, 8))
        self.assertEqual(UserNotification.objects.count(), 0)
