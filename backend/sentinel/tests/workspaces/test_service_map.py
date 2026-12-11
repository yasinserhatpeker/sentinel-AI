"""Declared service maps (spec demo-services-decoupling)."""

import json
import tempfile
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from rest_framework.test import APIClient

from sentinel.models import AuditEntry, ServiceMapEntry, Workspace, WorkspaceMembership
from sentinel.tests.helpers import DEMO_SERVICE_MAP, bearer_token, create_superuser
from sentinel.workspaces.scope import use_workspace
from sentinel.workspaces.service_map import ServiceMapInvalid, service_dependencies, validate_entries
from django.contrib.auth import get_user_model

SHOP = [
    {"service": "web", "description": "Storefront", "depends_on": ["cart", "search"]},
    {"service": "cart", "depends_on": ["db-proxy"]},
    {"service": "search", "depends_on": []},
    {"service": "db-proxy"},
]


class ServiceMapRulesTests(TestCase):
    def test_valid_map_is_normalised(self):
        entries = validate_entries(SHOP)
        self.assertEqual(entries[3], {"service": "db-proxy", "description": "", "depends_on": []})

    def test_rules(self):
        cases = {
            "service_map_invalid": [{"service": "a", "extra": 1}],
            "service_map_service_invalid": [{"service": "Web Shop"}],
            "service_map_service_duplicate": [{"service": "a"}, {"service": "a"}],
            "service_map_self_dependency": [{"service": "a", "depends_on": ["a"]}],
            "service_map_dependency_duplicate": [{"service": "a", "depends_on": ["b", "b"]}, {"service": "b"}],
            "service_map_dependency_unknown": [{"service": "a", "depends_on": ["ghost"]}],
            "service_map_description_invalid": [{"service": "a", "description": "x" * 161}],
            "service_map_too_many_services": [{"service": f"s{index}"} for index in range(201)],
        }
        for code, entries in cases.items():
            with self.subTest(code=code), self.assertRaisesMessage(ServiceMapInvalid, code):
                validate_entries(entries)
        with self.assertRaisesMessage(ServiceMapInvalid, "service_map_invalid"):
            validate_entries({"service": "a"})


class ServiceMapApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.acme = Workspace.objects.create(name="Acme", slug="acme")
        self.other = Workspace.objects.create(name="Other", slug="other")
        users = get_user_model().objects
        self.owner = users.create_user(username="owner", email="owner@example.test", password="LocalPassword-123!")
        self.viewer = users.create_user(username="viewer", email="viewer@example.test", password="LocalPassword-123!")
        WorkspaceMembership.objects.create(user=self.owner, workspace=self.acme, role="owner")
        WorkspaceMembership.objects.create(user=self.viewer, workspace=self.acme, role="viewer")

    def put(self, user, services, workspace="acme"):
        return self.client.put("/api/workspaces/v1/service-map/", {"services": services},
                               HTTP_AUTHORIZATION=bearer_token(user), HTTP_X_SENTINEL_WORKSPACE=workspace)

    def test_owner_replaces_the_map_and_it_is_audited(self):
        response = self.put(self.owner, SHOP)

        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["service"] for row in response.data["services"]], ["cart", "db-proxy", "search", "web"])
        entry = AuditEntry.objects.get(action="service_map.changed")
        self.assertEqual(entry.summary, {"services": 4, "edges": 3})
        self.assertEqual(sorted(service_dependencies(self.acme)), [("cart", "db-proxy"), ("web", "cart"), ("web", "search")])
        self.put(self.owner, [{"service": "web"}])
        self.assertEqual(service_dependencies(self.acme), ())

    def test_viewer_reads_but_cannot_replace(self):
        self.put(self.owner, SHOP)
        read = self.client.get("/api/workspaces/v1/service-map/", HTTP_AUTHORIZATION=bearer_token(self.viewer),
                               HTTP_X_SENTINEL_WORKSPACE="acme")
        self.assertEqual(len(read.data["services"]), 4)
        self.assertEqual(self.put(self.viewer, []).status_code, 403)
        self.assertEqual(ServiceMapEntry.objects.filter(workspace=self.acme).count(), 4)

    def test_invalid_map_changes_nothing(self):
        self.put(self.owner, SHOP)
        response = self.put(self.owner, [{"service": "a", "depends_on": ["ghost"]}])

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "service_map_dependency_unknown")
        self.assertEqual(ServiceMapEntry.objects.filter(workspace=self.acme).count(), 4)
        self.assertEqual(AuditEntry.objects.filter(action="service_map.changed").count(), 1)

    def test_maps_are_per_project(self):
        self.put(self.owner, SHOP)
        self.assertEqual(self.put(self.owner, SHOP, workspace="other").status_code, 404)
        self.assertEqual(service_dependencies(self.other), ())
        with use_workspace(self.acme):
            self.assertEqual(len(service_dependencies()), 3)


class LoadServiceMapCommandTests(TestCase):
    def test_file_is_loaded_into_the_named_project(self):
        acme = Workspace.objects.create(name="Acme", slug="acme")
        with tempfile.NamedTemporaryFile("w", suffix=".json") as handle:
            json.dump({"services": DEMO_SERVICE_MAP}, handle)
            handle.flush()
            out = StringIO()
            call_command("load_service_map", "acme", handle.name, stdout=out)
        self.assertIn("5 services, 4 dependencies", out.getvalue())
        self.assertEqual(len(service_dependencies(acme)), 4)
        self.assertTrue(AuditEntry.objects.filter(action="service_map.changed", workspace=acme).exists())

    def test_bad_input_is_refused(self):
        Workspace.objects.create(name="Acme", slug="acme")
        with self.assertRaisesMessage(CommandError, "workspace_not_found"):
            call_command("load_service_map", "missing", "/nonexistent.json")
        with self.assertRaisesMessage(CommandError, "service_map_file_unreadable"):
            call_command("load_service_map", "acme", "/nonexistent.json")
