"""Saved incident views, incident owner and profile (spec dashboard-saved-views-and-ownership)."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from sentinel.models import SAVED_VIEW_LIMIT, AuditEntry, Incident, IncidentTimelineEvent, SavedView, UserProfile, Workspace, WorkspaceMembership
from sentinel.tests.helpers import bearer_token
from sentinel.workspaces.scope import demo_workspace, use_workspace

ROLES = ("owner", "admin", "operator", "viewer")
FILTER = {"v": 1, "service": "payments-api", "severity": "critical", "tab": "open", "owner": "me"}


class PeopleFixtures(TestCase):
    def setUp(self):
        self.client = APIClient()
        demo_workspace()
        self.acme = Workspace.objects.create(name="Acme", slug="acme", plan=Workspace.Plan.ENTERPRISE)
        self.other = Workspace.objects.create(name="Other", slug="other")
        self.users = {}
        for role in ROLES:
            user = get_user_model().objects.create_user(username=f"{role}@acme.test", email=f"{role}@acme.test", password="unused-Password-123", first_name=role.title())
            WorkspaceMembership.objects.create(user=user, workspace=self.acme, role=role)
            self.users[role] = user
        self.outsider = get_user_model().objects.create_user(username="out@other.test", email="out@other.test", password="unused-Password-123")
        WorkspaceMembership.objects.create(user=self.outsider, workspace=self.other, role="owner")
        now = timezone.now()
        with use_workspace(self.acme):
            self.incident = Incident.objects.create(environment="production", root_service="api", severity="warning",
                                                    started_at=now - timedelta(minutes=10), last_seen_at=now - timedelta(minutes=5))
        self.now = now

    def call(self, method, path, user, slug="acme", **data):
        headers = {"HTTP_AUTHORIZATION": bearer_token(user), "HTTP_X_SENTINEL_WORKSPACE": slug}
        if method == "get":
            return self.client.get(path, data, **headers)
        return getattr(self.client, method)(path, data, format="json", **headers)

    def code(self, response):
        return response.json().get("error", {}).get("code") if response.content else None


class SavedViewTests(PeopleFixtures):
    def test_views_are_personal_and_scoped_to_the_workspace(self):
        operator, viewer = self.users["operator"], self.users["viewer"]
        created = self.call("post", "/api/views/v1/", operator, name="Ödemeler kritik", filter=FILTER)
        self.assertEqual(created.status_code, 201)
        view_id = created.json()["view"]["id"]
        self.assertEqual(created.json()["view"]["filter"], FILTER)
        self.assertEqual([item["name"] for item in self.call("get", "/api/views/v1/", operator).json()["results"]], ["Ödemeler kritik"])
        # Another person in the same workspace sees nothing and cannot touch it.
        self.assertEqual(self.call("get", "/api/views/v1/", viewer).json()["results"], [])
        self.assertEqual(self.call("put", f"/api/views/v1/{view_id}/", viewer, name="x", filter=FILTER).status_code, 404)
        self.assertEqual(self.call("delete", f"/api/views/v1/{view_id}/", viewer).status_code, 404)
        # The same person in another workspace does not see it either.
        WorkspaceMembership.objects.create(user=operator, workspace=self.other, role="operator")
        self.assertEqual(self.call("get", "/api/views/v1/", operator, slug="other").json()["results"], [])
        renamed = self.call("put", f"/api/views/v1/{view_id}/", operator, name="Ödemeler", filter={**FILTER, "tab": "all"})
        self.assertEqual(renamed.json()["view"]["name"], "Ödemeler")
        self.assertEqual(self.call("delete", f"/api/views/v1/{view_id}/", operator).status_code, 204)
        self.assertFalse(SavedView.objects.exists())

    def test_viewers_may_save_views(self):
        self.assertEqual(self.call("post", "/api/views/v1/", self.users["viewer"], name="Benim", filter=FILTER).status_code, 201)

    def test_malformed_filters_fail_closed(self):
        user = self.users["operator"]
        for bad in (
            {**FILTER, "extra": 1}, {**FILTER, "v": 2}, {**FILTER, "severity": "normal"},
            {**FILTER, "tab": "closed"}, {**FILTER, "service": "Bad Service"}, {**FILTER, "owner": "someone"}, "x",
        ):
            self.assertEqual(self.call("post", "/api/views/v1/", user, name="v", filter=bad).status_code, 400, bad)
        self.assertEqual(self.call("post", "/api/views/v1/", user, name="x" * 49, filter=FILTER).status_code, 400)
        self.assertEqual(self.call("post", "/api/views/v1/", user, name="v", filter=FILTER, shared=True).status_code, 400)
        self.assertFalse(SavedView.objects.exists())

    def test_names_are_unique_and_the_count_is_limited(self):
        user = self.users["operator"]
        self.call("post", "/api/views/v1/", user, name="A", filter=FILTER)
        self.assertEqual(self.code(self.call("post", "/api/views/v1/", user, name="A", filter=FILTER)), "saved_view_name_taken")
        for index in range(1, SAVED_VIEW_LIMIT):
            self.assertEqual(self.call("post", "/api/views/v1/", user, name=f"V{index}", filter=FILTER).status_code, 201)
        self.assertEqual(self.code(self.call("post", "/api/views/v1/", user, name="one more", filter=FILTER)), "saved_view_limit_reached")


class IncidentOwnerTests(PeopleFixtures):
    def path(self):
        return f"/api/incidents/v1/{self.incident.pk}/owner/"

    def body(self, owner):
        return {"environment": "production", "service": "*", "owner": owner}

    def test_take_sets_owner_moves_open_to_investigating_and_is_audited(self):
        operator = self.users["operator"]
        response = self.call("put", self.path(), operator, **self.body("me"))
        self.assertEqual(response.status_code, 200)
        incident = response.json()["incident"]
        self.assertEqual(incident["owner"], {"id": operator.pk, "name": "Operator"})
        self.assertEqual(incident["status"], "investigating")
        with use_workspace(self.acme):
            events = list(IncidentTimelineEvent.objects.filter(incident=self.incident).values_list("event_type", flat=True))
        self.assertIn("owner_changed", events)
        self.assertIn("status_changed", events)
        actions = set(AuditEntry.objects.filter(workspace=self.acme).values_list("action", flat=True))
        self.assertTrue({"incident.owner_changed", "incident.status_changed"} <= actions)
        # Taking it again changes nothing and writes no second entry.
        self.call("put", self.path(), operator, **self.body("me"))
        self.assertEqual(AuditEntry.objects.filter(action="incident.owner_changed").count(), 1)

    def test_assign_to_another_member_and_clear(self):
        admin, operator = self.users["admin"], self.users["operator"]
        assigned = self.call("put", self.path(), admin, **self.body(operator.pk)).json()["incident"]
        self.assertEqual(assigned["owner"]["id"], operator.pk)
        # Assigning someone else leaves the status alone.
        self.assertEqual(assigned["status"], "open")
        cleared = self.call("put", self.path(), admin, **self.body(None)).json()["incident"]
        self.assertIsNone(cleared["owner"])

    def test_owner_must_be_a_member_who_may_handle_incidents(self):
        admin = self.users["admin"]
        self.assertEqual(self.code(self.call("put", self.path(), admin, **self.body(self.outsider.pk))), "incident_owner_not_member")
        self.assertEqual(self.code(self.call("put", self.path(), admin, **self.body(self.users["viewer"].pk))), "incident_owner_not_member")
        for bad in ("someone", True, -1, 1.5, [1]):
            self.assertEqual(self.call("put", self.path(), admin, **self.body(bad)).status_code, 400, bad)

    def test_viewers_and_other_workspaces_are_refused(self):
        self.assertEqual(self.call("put", self.path(), self.users["viewer"], **self.body("me")).status_code, 403)
        self.assertEqual(self.call("get", "/api/incidents/v1/owners/", self.users["viewer"]).status_code, 403)
        self.assertEqual(self.call("put", self.path(), self.outsider, slug="other", **self.body("me")).status_code, 404)
        self.assertEqual(self.call("put", self.path(), self.users["operator"], **{**self.body("me"), "environment": "staging"}).status_code, 404)

    def test_candidates_are_members_who_may_handle_incidents(self):
        people = self.call("get", "/api/incidents/v1/owners/", self.users["operator"]).json()["results"]
        self.assertEqual({item["name"] for item in people}, {"Owner", "Admin", "Operator"})
        self.assertNotIn("email", people[0])

    def test_list_shows_owner_and_filters_by_it(self):
        operator = self.users["operator"]
        with use_workspace(self.acme):
            free = Incident.objects.create(environment="production", root_service="db", severity="critical",
                                           started_at=self.now - timedelta(minutes=8), last_seen_at=self.now - timedelta(minutes=2))
        self.call("put", self.path(), operator, **self.body("me"))
        query = {"environment": "production", "service": "*", "start": (self.now - timedelta(hours=1)).isoformat(), "end": (self.now + timedelta(hours=1)).isoformat()}
        mine = self.call("get", "/api/incidents/v1/", operator, **query, owner="me").json()["results"]
        self.assertEqual([item["id"] for item in mine], [str(self.incident.pk)])
        self.assertEqual(mine[0]["owner"]["name"], "Operator")
        nobody = self.call("get", "/api/incidents/v1/", operator, **query, owner="none").json()["results"]
        self.assertEqual([item["id"] for item in nobody], [str(free.pk)])
        self.assertEqual(self.call("get", "/api/incidents/v1/", operator, **query, owner="bob").status_code, 400)

    def test_leaving_the_workspace_clears_ownership_and_views(self):
        operator = self.users["operator"]
        self.call("put", self.path(), operator, **self.body("me"))
        self.call("post", "/api/views/v1/", operator, name="Benim", filter=FILTER)
        membership = WorkspaceMembership.objects.get(user=operator, workspace=self.acme)
        self.assertEqual(self.call("delete", f"/api/workspaces/v1/members/{membership.pk}/", self.users["owner"]).status_code, 204)
        with use_workspace(self.acme):
            self.assertIsNone(Incident.objects.get(pk=self.incident.pk).owner_id)
        self.assertFalse(SavedView.objects.filter(user=operator).exists())


class ProfileTests(PeopleFixtures):
    def test_read_and_update_own_profile(self):
        user = self.users["viewer"]
        profile = self.call("get", "/api/me/v1/profile/", user, slug="").json()
        self.assertEqual((profile["name"], profile["language"], profile["theme"]), ("Viewer", "tr", "light"))
        updated = self.call("patch", "/api/me/v1/profile/", user, name="Yeni Ad", language="en", theme="dark").json()
        self.assertEqual((updated["name"], updated["language"], updated["theme"]), ("Yeni Ad", "en", "dark"))
        self.assertEqual(UserProfile.objects.get(user=user).language, "en")
        entry = AuditEntry.objects.get(action="account.profile_updated")
        self.assertEqual(entry.summary, {"fields": "language,name,theme"})

    def test_only_name_language_and_theme_change(self):
        user = self.users["viewer"]
        for bad in ({"email": "x@y.test"}, {"username": "x"}, {"language": "de"}, {"theme": "blue"}, {"name": ""}, {}):
            self.assertEqual(self.call("patch", "/api/me/v1/profile/", user, slug="", **bad).status_code, 400, bad)
        user.refresh_from_db()
        self.assertEqual(user.email, "viewer@acme.test")

    def test_needs_sign_in(self):
        self.assertEqual(self.client.get("/api/me/v1/profile/").status_code, 401)
