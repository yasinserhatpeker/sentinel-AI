"""Several projects per account: selection, list, create, rename and reset."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from sentinel.models import Incident, IngestionKey, Workspace, WorkspaceMembership, WorkspaceService
from sentinel.tests.helpers import bearer_token, create_superuser
from sentinel.workspaces.scope import demo_workspace, use_workspace


class ProjectTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        demo_workspace()
        self.user = get_user_model().objects.create_user(username="ada@example.test", email="ada@example.test", password="unused-Password-123")
        self.shop = Workspace.objects.create(name="Shop", slug="shop")
        self.blog = Workspace.objects.create(name="Blog", slug="blog", plan=Workspace.Plan.PREMIUM)
        WorkspaceMembership.objects.create(user=self.user, workspace=self.shop, role=WorkspaceMembership.Role.OWNER)
        WorkspaceMembership.objects.create(user=self.user, workspace=self.blog, role=WorkspaceMembership.Role.OPERATOR)
        now = timezone.now()
        for workspace in (self.shop, self.blog):
            with use_workspace(workspace):
                Incident.objects.create(environment="production", root_service=f"{workspace.slug}-api", severity="warning",
                                        started_at=now - timedelta(minutes=10), last_seen_at=now - timedelta(minutes=5))

    def call(self, method, path, user=None, slug=None, **data):
        headers = {"HTTP_AUTHORIZATION": bearer_token(user or self.user)}
        if slug is not None:
            headers["HTTP_X_SENTINEL_WORKSPACE"] = slug
        return getattr(self.client, method)(path, data or None, format="json", **headers)

    def incident_services(self, slug=None):
        now = timezone.now()
        response = self.client.get("/api/incidents/v1/", {
            "environment": "production", "service": "*",
            "start": (now - timedelta(hours=1)).isoformat(), "end": (now + timedelta(minutes=1)).isoformat(),
        }, HTTP_AUTHORIZATION=bearer_token(self.user), **({"HTTP_X_SENTINEL_WORKSPACE": slug} if slug else {}))
        return [item["root_service"] for item in response.json()["results"]]

    def test_member_reads_the_selected_project_and_lands_on_the_first(self):
        self.assertEqual(self.incident_services(), ["shop-api"])
        self.assertEqual(self.incident_services("blog"), ["blog-api"])
        self.assertEqual(self.call("get", "/api/workspaces/v1/current/").json()["slug"], "shop")

    def test_role_comes_from_the_selected_project(self):
        self.assertEqual(self.call("get", "/api/workspaces/v1/current/", slug="shop").json()["role"], "owner")
        self.assertEqual(self.call("get", "/api/workspaces/v1/current/", slug="blog").json()["role"], "operator")
        self.assertEqual(self.call("post", "/api/workspaces/v1/keys/", slug="shop").status_code, 201)
        self.assertEqual(self.call("post", "/api/workspaces/v1/keys/", slug="blog").status_code, 403)

    def test_list_holds_the_callers_projects_with_roles(self):
        listed = self.call("get", "/api/workspaces/v1/").json()
        self.assertEqual(listed["schema_version"], "workspaces.v2")
        self.assertEqual([(item["slug"], item["role"]) for item in listed["results"]], [("shop", "owner"), ("blog", "operator")])

    def test_free_account_opens_one_project(self):
        self.assertEqual(self.call("post", "/api/workspaces/v1/", name="Second").json(), {"error": {"code": "project_limit_reached"}})
        self.assertEqual(self.call("post", "/api/workspaces/v1/", name="  ").json(), {"error": {"code": "workspace_name_invalid"}})
        account = self.call("get", "/api/workspaces/v1/").json()["account"]
        self.assertEqual(account, {"plan": "free", "project_count": 1, "project_limit": 1}, "operator projects do not count")

    def test_premium_account_opens_five_projects_and_new_ones_are_premium(self):
        self.shop.plan = Workspace.Plan.PREMIUM
        self.shop.save()
        free = Workspace.objects.create(name="Old free", slug="old-free")
        WorkspaceMembership.objects.create(user=self.user, workspace=free, role=WorkspaceMembership.Role.OWNER)
        created = []
        for name in ("Three", "Four", "  Yeni Proje  "):
            response = self.call("post", "/api/workspaces/v1/", name=name)
            self.assertEqual(response.status_code, 201)
            created.append(response.json())
        self.assertEqual((created[-1]["name"], created[-1]["plan"], created[-1]["role"]), ("Yeni Proje", "premium", "owner"))
        self.assertTrue(WorkspaceMembership.objects.filter(user=self.user, workspace__slug=created[-1]["slug"], role="owner").exists())
        self.assertEqual(self.call("post", "/api/workspaces/v1/", name="Sixth").json(), {"error": {"code": "project_limit_reached"}})
        free.refresh_from_db()
        self.assertEqual(free.plan, "free", "existing free projects keep their plan")
        self.assertEqual(self.call("get", "/api/workspaces/v1/").json()["account"], {"plan": "premium", "project_count": 5, "project_limit": 5})

    def test_enterprise_account_has_no_project_limit(self):
        self.shop.plan = Workspace.Plan.ENTERPRISE
        self.shop.save()
        for name in ("A", "B", "C", "D", "E", "F"):
            self.assertEqual(self.call("post", "/api/workspaces/v1/", name=name).json()["plan"], "enterprise")
        self.assertIsNone(self.call("get", "/api/workspaces/v1/").json()["account"]["project_limit"])

    def test_account_plan_command_changes_every_owned_project_only(self):
        from io import StringIO

        from django.core.management import call_command
        from django.core.management.base import CommandError

        second = Workspace.objects.create(name="Second", slug="second")
        WorkspaceMembership.objects.create(user=self.user, workspace=second, role=WorkspaceMembership.Role.OWNER)
        out = StringIO()
        call_command("set_account_plan", "ADA@example.test", "enterprise", stdout=out)
        self.assertIn("projects=2 project_limit=unlimited", out.getvalue())
        self.assertNotIn("ada@", out.getvalue())
        plans = dict(Workspace.objects.values_list("slug", "plan"))
        self.assertEqual((plans["shop"], plans["second"], plans["blog"], plans["demo"]), ("enterprise", "enterprise", "premium", "enterprise"), "the operator project and the demo stay")
        with self.assertRaises(CommandError):
            call_command("set_account_plan", "nobody@example.test", "premium", stdout=StringIO())

    def test_superuser_creates_without_a_limit(self):
        admin = create_superuser()
        for name in ("One", "Two"):
            self.assertEqual(self.call("post", "/api/workspaces/v1/", user=admin, name=name).status_code, 201)
        account = self.call("get", "/api/workspaces/v1/", user=admin).json()["account"]
        self.assertEqual((account["plan"], account["project_limit"]), ("enterprise", None))

    def test_owner_renames_and_the_slug_stays(self):
        renamed = self.call("patch", "/api/workspaces/v1/current/", slug="shop", name="Mağaza API")
        self.assertEqual((renamed.status_code, renamed.json()["name"], renamed.json()["slug"]), (200, "Mağaza API", "shop"))
        self.assertEqual(self.call("patch", "/api/workspaces/v1/current/", slug="blog", name="X").json(), {"error": {"code": "workspace_owner_required"}})
        admin = create_superuser()
        self.assertEqual(self.call("patch", "/api/workspaces/v1/current/", user=admin, name="X").json(), {"error": {"code": "demo_workspace_readonly"}})
        self.assertEqual(self.call("patch", "/api/workspaces/v1/current/", slug="shop", name="x" * 97).status_code, 400)

    def test_reset_revokes_keys_clears_services_and_keeps_data(self):
        key, _ = IngestionKey.issue(self.shop)
        WorkspaceService.objects.create(workspace=self.shop, environment="production", service="shop-api")
        reset = self.call("post", "/api/workspaces/v1/current/reset/", slug="shop").json()
        self.assertEqual((reset["revoked_keys"], reset["cleared_services"], reset["service_count"], reset["default_environment"]), (1, 1, 0, None))
        key.refresh_from_db()
        self.assertFalse(key.is_active)
        self.assertEqual(self.incident_services("shop"), ["shop-api"])
        again = self.call("post", "/api/workspaces/v1/current/reset/", slug="shop").json()
        self.assertEqual((again["revoked_keys"], again["cleared_services"]), (0, 0))
        self.assertEqual(self.call("post", "/api/workspaces/v1/current/reset/", slug="blog").status_code, 403)
        admin = create_superuser()
        self.assertEqual(self.call("post", "/api/workspaces/v1/current/reset/", user=admin).json(), {"error": {"code": "demo_workspace_readonly"}})

    def test_demo_backfill_keeps_members_of_other_projects_out_of_the_demo(self):
        from io import StringIO

        from django.contrib.auth.models import Group
        from django.core.management import call_command

        from sentinel.auth.permissions import OPERATOR_GROUP

        group, _ = Group.objects.get_or_create(name=OPERATOR_GROUP)
        self.user.groups.add(group)
        call_command("assign_demo_workspace", stdout=StringIO())
        call_command("assign_demo_workspace", stdout=StringIO())
        self.assertEqual(set(WorkspaceMembership.objects.filter(user=self.user).values_list("workspace__slug", flat=True)), {"shop", "blog"})
