from datetime import UTC, datetime, timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import get_resolver
from django.utils import timezone
from opentelemetry.proto.collector.metrics.v1.metrics_service_pb2 import ExportMetricsServiceRequest
from rest_framework.test import APIClient
from rest_framework.views import APIView

from sentinel.auth.permissions import OPERATOR_GROUP
from sentinel.models import (
    Incident,
    IngestionKey,
    TelemetryAggregate,
    TelemetryEvent,
    Workspace,
    WorkspaceMembership,
    WorkspaceService,
)
from sentinel.tasks import aggregate_completed_telemetry_minute
from sentinel.tests.helpers import bearer_token, create_superuser
from sentinel.tests.ingestion.test_otlp_ingestion import TEST_KEY, attribute
from sentinel.workspaces.scope import demo_workspace, use_workspace
from sentinel.workspaces.resolution import WorkspaceScopedView

LOCMEM = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}


def make_member(workspace, username, role=WorkspaceMembership.Role.OWNER):
    user = get_user_model().objects.create_user(username=username, email=username, password="unused-Password-123")
    WorkspaceMembership.objects.create(user=user, workspace=workspace, role=role)
    return user


def make_incident(environment="local", service="orders-api"):
    now = timezone.now()
    return Incident.objects.create(
        environment=environment, root_service=service, severity="warning",
        started_at=now - timedelta(minutes=10), last_seen_at=now - timedelta(minutes=5),
    )


class WorkspaceScopeTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.demo = demo_workspace()
        self.acme = Workspace.objects.create(name="Acme", slug="acme")
        self.globex = Workspace.objects.create(name="Globex", slug="globex")
        with use_workspace(self.acme):
            self.acme_incident = make_incident("production")
        with use_workspace(self.globex):
            self.globex_incident = make_incident("production")
        self.demo_incident = make_incident()
        self.acme_owner = make_member(self.acme, "owner@acme.test")

    def incidents(self, user, environment="production", **headers):
        now = timezone.now()
        return self.client.get("/api/incidents/v1/", {
            "environment": environment, "service": "*",
            "start": (now - timedelta(hours=1)).isoformat(), "end": (now + timedelta(minutes=1)).isoformat(),
        }, HTTP_AUTHORIZATION=bearer_token(user), **headers)

    def detail(self, user, incident, environment="production", **headers):
        return self.client.get(
            f"/api/incidents/v1/{incident.pk}/", {"environment": environment, "service": "*"},
            HTTP_AUTHORIZATION=bearer_token(user), **headers,
        )

    def test_member_sees_only_its_workspace_and_gets_404_for_another(self):
        listed = self.incidents(self.acme_owner)
        self.assertEqual(listed.status_code, 200)
        self.assertEqual([item["id"] for item in listed.json()["results"]], [str(self.acme_incident.pk)])
        self.assertEqual(self.detail(self.acme_owner, self.acme_incident).status_code, 200)
        self.assertEqual(self.detail(self.acme_owner, self.globex_incident).status_code, 404)
        self.assertEqual(self.detail(self.acme_owner, self.demo_incident, environment="local").status_code, 404)

    def test_member_cannot_select_a_workspace_they_do_not_belong_to(self):
        self.assertEqual(self.incidents(self.acme_owner, HTTP_X_SENTINEL_WORKSPACE="globex").status_code, 404)
        self.assertEqual(self.incidents(self.acme_owner, HTTP_X_SENTINEL_WORKSPACE="missing").status_code, 404)
        listed = self.incidents(self.acme_owner, HTTP_X_SENTINEL_WORKSPACE="acme")
        self.assertEqual([item["id"] for item in listed.json()["results"]], [str(self.acme_incident.pk)])

    def test_superuser_defaults_to_demo_and_selects_any_workspace(self):
        admin = create_superuser()
        demo = self.incidents(admin, environment="local")
        self.assertEqual([item["id"] for item in demo.json()["results"]], [str(self.demo_incident.pk)])
        globex = self.incidents(admin, HTTP_X_SENTINEL_WORKSPACE="globex")
        self.assertEqual([item["id"] for item in globex.json()["results"]], [str(self.globex_incident.pk)])
        self.assertEqual(self.incidents(admin, HTTP_X_SENTINEL_WORKSPACE="missing").status_code, 404)
        current = self.client.get("/api/workspaces/v1/current/", HTTP_AUTHORIZATION=bearer_token(admin), HTTP_X_SENTINEL_WORKSPACE="acme")
        self.assertEqual((current.json()["slug"], current.json()["role"]), ("acme", "superuser"))
        listed = self.client.get("/api/workspaces/v1/", HTTP_AUTHORIZATION=bearer_token(admin))
        self.assertEqual({item["slug"] for item in listed.json()["results"]}, {"demo", "acme", "globex"})
        own = self.client.get("/api/workspaces/v1/", HTTP_AUTHORIZATION=bearer_token(self.acme_owner))
        self.assertEqual([(item["slug"], item["role"]) for item in own.json()["results"]], [("acme", "owner")])

    def test_demo_workspace_keeps_the_local_environment_only(self):
        admin = create_superuser()
        self.assertEqual(self.incidents(admin, environment="production").status_code, 400)
        self.assertEqual(self.incidents(self.acme_owner, environment="staging").status_code, 200)

    def test_group_operator_without_membership_stays_in_demo(self):
        operator = get_user_model().objects.create_user(username="operator@example.test", password="unused")
        operator.groups.add(Group.objects.get_or_create(name=OPERATOR_GROUP)[0])
        listed = self.incidents(operator, environment="local")
        self.assertEqual([item["id"] for item in listed.json()["results"]], [str(self.demo_incident.pk)])

    def test_user_without_workspace_or_group_is_refused(self):
        stranger = get_user_model().objects.create_user(username="stranger@example.test", password="unused")
        self.assertEqual(self.incidents(stranger).status_code, 403)

    def test_fault_experiments_stay_in_the_demo_workspace(self):
        admin = create_superuser()
        response = self.client.post("/api/fault-experiments/v1/", {
            "environment": "local", "service": "orders-api", "fault_type": "high_latency", "duration_seconds": 60,
        }, format="json", HTTP_AUTHORIZATION=bearer_token(admin), HTTP_X_SENTINEL_WORKSPACE="acme")
        self.assertEqual(response.status_code, 403)

    def test_every_dashboard_data_view_activates_a_workspace(self):
        unscoped = {
            "HealthView", "TelemetryIngestView", "OtlpTracesView", "OtlpMetricsView",
            "TechnicalEvidenceIngestView", "DeploymentIngestView", "CsrfView", "LoginView", "RefreshView", "LogoutView", "SignupView",
            # Single sign-on: browser navigations before any session, and linking for the signed-in user.
            "SsoStartView", "SsoCallbackView", "SsoLinkView",
            "WorkspaceListView",
            # Joins a project the caller is not a member of yet; the project comes from the token.
            "InvitationAcceptView",
            # The signed-in person's own language, theme and name: the same in every project.
            "ProfileView",
        }
        views = []
        for pattern in get_resolver().url_patterns:
            for nested in getattr(pattern, "url_patterns", [pattern]):
                view = getattr(getattr(nested, "callback", None), "view_class", None)
                if view is not None and issubclass(view, APIView):
                    views.append(view)
        self.assertTrue(views)
        for view in views:
            if view.__name__ not in unscoped:
                self.assertTrue(issubclass(view, WorkspaceScopedView), view.__name__)


class WorkspaceTaskTests(TestCase):
    def test_tasks_keep_same_named_services_apart(self):
        acme = Workspace.objects.create(name="Acme", slug="acme")
        minute = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
        for workspace, value in ((demo_workspace(), 10.0), (acme, 90.0)):
            with use_workspace(workspace):
                TelemetryEvent.objects.create(
                    event_id=f"00000000-0000-4000-8000-0000000000{int(value):02d}", schema_version="telemetry.v1",
                    observed_at=minute + timedelta(seconds=10), environment="local", service="orders-api",
                    instance="orders-1", metric_name="runtime.cpu.usage", metric_value=value, dimensions_fingerprint="x",
                )
        aggregate_completed_telemetry_minute.apply(kwargs={"window_start": minute.isoformat()}).get()
        rows = {row.workspace_id: row.average for row in TelemetryAggregate.all_workspaces.all()}
        self.assertEqual(rows, {demo_workspace().pk: 10.0, acme.pk: 90.0})
        with use_workspace(acme):
            self.assertEqual([row.average for row in TelemetryAggregate.objects.all()], [90.0])


class AssignDemoWorkspaceTests(TestCase):
    def test_backfill_attaches_rows_and_operators_idempotently(self):
        incident = make_incident()
        Incident.all_workspaces.filter(pk=incident.pk).update(workspace=None)
        operator = get_user_model().objects.create_user(username="op@example.test", password="unused")
        operator.groups.add(Group.objects.get_or_create(name=OPERATOR_GROUP)[0])
        output = StringIO()
        call_command("assign_demo_workspace", stdout=output)
        self.assertIn("Incident: 1 rows assigned", output.getvalue())
        self.assertEqual(Incident.all_workspaces.get(pk=incident.pk).workspace, demo_workspace())
        self.assertEqual(WorkspaceMembership.objects.get(user=operator).workspace, demo_workspace())
        again = StringIO()
        call_command("assign_demo_workspace", stdout=again)
        self.assertIn("Incident: 0 rows assigned", again.getvalue())
        self.assertEqual(WorkspaceMembership.objects.filter(user=operator).count(), 1)

    def test_plan_command_changes_the_plan(self):
        Workspace.objects.create(name="Acme", slug="acme")
        out = StringIO()
        call_command("set_workspace_plan", "acme", "premium", stdout=out)
        self.assertEqual(Workspace.objects.get(slug="acme").plan, "premium")
        self.assertEqual(out.getvalue().strip(), "acme: plan=premium")


@override_settings(CACHES=LOCMEM)
class SignupTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)

    def csrf(self):
        self.client.get("/api/auth/csrf/")
        return self.client.cookies["csrftoken"].value

    def signup(self, email="ada@example.test", password="Lovelace-Engine-1843", **extra):
        payload = {"name": "Ada", "email": email, "password": password, "workspace_name": "Analytical Engines", **extra}
        return self.client.post("/api/auth/signup/", payload, format="json", HTTP_X_CSRFTOKEN=self.csrf())

    def test_signup_creates_user_free_workspace_owner_and_session(self):
        response = self.signup()
        self.assertEqual(response.status_code, 201)
        self.assertIn("access", response.json())
        self.assertEqual(response.json()["user"]["role"], "operator")
        self.assertIn("sentinel_refresh", response.cookies)
        membership = WorkspaceMembership.objects.get(user__email="ada@example.test")
        self.assertEqual((membership.role, membership.workspace.plan, membership.workspace.slug), ("owner", "free", "analytical-engines"))
        self.assertTrue(membership.user.check_password("Lovelace-Engine-1843"))

    def test_duplicate_email_and_weak_password_are_refused(self):
        self.assertEqual(self.signup().status_code, 201)
        duplicate = self.signup(email="ADA@example.test")
        self.assertEqual(duplicate.status_code, 400)
        self.assertEqual(duplicate.json()["error"]["code"], "signup_email_taken")
        weak = self.signup(email="bob@example.test", password="password")
        self.assertEqual((weak.status_code, weak.json()["error"]["code"]), (400, "signup_password_weak"))
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_csrf_is_required(self):
        response = APIClient(enforce_csrf_checks=True).post("/api/auth/signup/", {
            "name": "Ada", "email": "x@example.test", "password": "Lovelace-Engine-1843", "workspace_name": "X",
        }, format="json")
        self.assertEqual(response.status_code, 403)

    def test_repeated_attempts_are_throttled(self):
        for index in range(5):
            self.signup(email=f"user{index}@example.test", password="short")
        self.assertEqual(self.signup(email="late@example.test").status_code, 429)


@override_settings(OTLP_INGEST_KEY=TEST_KEY, CACHES=LOCMEM)
class IngestionKeyAndQuotaTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.workspace = Workspace.objects.create(name="Acme", slug="acme")
        self.owner = make_member(self.workspace, "owner@acme.test")
        self.end = timezone.now().replace(microsecond=0) - timedelta(seconds=5)

    def create_key(self, user=None):
        return self.client.post("/api/workspaces/v1/keys/", {"label": "collector"}, format="json",
                                HTTP_AUTHORIZATION=bearer_token(user or self.owner))

    def metrics(self, *services, environment="production"):
        request = ExportMetricsServiceRequest()
        for service in services:
            resource_metrics = request.resource_metrics.add()
            resource_metrics.resource.attributes.extend([
                attribute("service.name", service), attribute("deployment.environment.name", environment),
                attribute("service.instance.id", f"{service}-1"),
            ])
            metric = resource_metrics.scope_metrics.add().metrics.add()
            metric.name = "container.cpu.utilization"
            point = metric.gauge.data_points.add()
            point.time_unix_nano = int(self.end.timestamp() * 1e9)
            point.as_double = 0.4
        return request.SerializeToString()

    def send(self, token, body):
        return self.client.generic("POST", "/api/otlp/v1/metrics", body, content_type="application/x-protobuf",
                                   HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_key_is_shown_once_stored_hashed_and_revocable(self):
        created = self.create_key()
        self.assertEqual(created.status_code, 201)
        token = created.json()["token"]
        key = IngestionKey.objects.get()
        self.assertTrue(token.startswith(f"snt_{key.prefix}_"))
        self.assertNotIn(token.split("_", 2)[2], key.secret_hash)
        listed = self.client.get("/api/workspaces/v1/keys/", HTTP_AUTHORIZATION=bearer_token(self.owner)).json()["results"]
        self.assertNotIn("token", listed[0])
        self.assertEqual(self.send(token, self.metrics("api")).status_code, 200)
        revoked = self.client.post(f"/api/workspaces/v1/keys/{key.pk}/revoke/", HTTP_AUTHORIZATION=bearer_token(self.owner))
        self.assertFalse(revoked.json()["key"]["active"])
        self.assertEqual(self.send(token, self.metrics("api")).status_code, 401)
        self.assertEqual(self.send(f"snt_{key.prefix}_wrong", self.metrics("api")).status_code, 401)

    def test_operator_member_cannot_manage_keys(self):
        operator = make_member(self.workspace, "op@acme.test", role=WorkspaceMembership.Role.OPERATOR)
        self.assertEqual(self.create_key(operator).status_code, 403)

    def test_free_plan_accepts_any_number_of_services(self):
        import uuid

        token = self.create_key().json()["token"]
        auth = {"HTTP_AUTHORIZATION": f"Bearer {token}"}
        self.assertEqual(self.send(token, self.metrics("api", "web", "worker")).status_code, 200)
        self.assertEqual(self.send(token, self.metrics("billing", "search")).status_code, 200)
        evidence = {"schema_version": "technical-evidence.v1", "events": [{
            "event_id": str(uuid.uuid4()), "observed_at": timezone.now().isoformat(), "kind": "log",
            "environment": "production", "service": "mailer", "event_code": "request.completed",
        }]}
        self.assertEqual(self.client.post("/api/technical-evidence/v1/", evidence, format="json", **auth).status_code, 202)
        release = {"schema_version": "deployment.v1", "events": [{
            "event_id": str(uuid.uuid4()), "deployed_at": timezone.now().isoformat(), "environment": "production",
            "service": "gateway", "deployment_id": "v1",
        }]}
        self.assertEqual(self.client.post("/api/deployments/v1/", release, format="json", **auth).status_code, 202)
        self.assertEqual(WorkspaceService.objects.filter(workspace=self.workspace).count(), 7)
        usage = self.client.get("/api/workspaces/v1/current/", HTTP_AUTHORIZATION=bearer_token(self.owner)).json()
        self.assertEqual((usage["plan"], usage["service_count"], usage["service_limit"], usage["default_environment"]), ("free", 7, None, "production"))

    def test_workspace_telemetry_lands_in_its_workspace_only(self):
        token = self.create_key().json()["token"]
        self.send(token, self.metrics("api"))
        self.assertTrue(TelemetryEvent.all_workspaces.filter(workspace=self.workspace).exists())
        self.assertFalse(TelemetryEvent.objects.exists())  # the demo default scope sees none of it

    def test_demo_collector_key_still_ingests_into_demo(self):
        body = self.metrics("notifications-api", environment="local")
        self.assertEqual(self.send(TEST_KEY, body).status_code, 200)
        self.assertEqual(TelemetryEvent.all_workspaces.get().workspace, demo_workspace())
        self.assertTrue(WorkspaceService.objects.filter(workspace=demo_workspace(), service="notifications-api").exists())

    def test_demo_collector_cannot_send_other_environments(self):
        self.send(TEST_KEY, self.metrics("notifications-api", environment="production"))
        self.assertFalse(TelemetryEvent.all_workspaces.exists())
