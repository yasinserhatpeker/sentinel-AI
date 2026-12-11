"""Workspace roles, member management and the audit trail (spec workspace-roles-and-audit)."""

import json
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from sentinel.audit import SUMMARY_KEYS, AuditSummaryRejected, purge_expired_entries, record
from sentinel.auth.permissions import ACTIONS
from sentinel.models import AuditEntry, Incident, IngestionKey, Workspace, WorkspaceInvitation, WorkspaceMembership
from sentinel.tests.helpers import bearer_token, create_superuser
from sentinel.workspaces.scope import demo_workspace, use_workspace

ROLES = ("owner", "admin", "operator", "viewer")


class RoleFixtures(TestCase):
    def setUp(self):
        self.client = APIClient()
        demo_workspace()
        self.acme = Workspace.objects.create(name="Acme", slug="acme", plan=Workspace.Plan.ENTERPRISE)
        self.other = Workspace.objects.create(name="Other", slug="other")
        self.users = {}
        for role in ROLES:
            user = get_user_model().objects.create_user(username=f"{role}@acme.test", email=f"{role}@acme.test", password="unused-Password-123")
            WorkspaceMembership.objects.create(user=user, workspace=self.acme, role=role)
            self.users[role] = user
        self.outsider = get_user_model().objects.create_user(username="out@other.test", email="out@other.test", password="unused-Password-123")
        WorkspaceMembership.objects.create(user=self.outsider, workspace=self.other, role="owner")
        now = timezone.now()
        with use_workspace(self.acme):
            self.incident = Incident.objects.create(environment="production", root_service="api", severity="warning",
                                                    started_at=now - timedelta(minutes=10), last_seen_at=now - timedelta(minutes=5))

    def call(self, method, path, user, slug="acme", **data):
        headers = {"HTTP_AUTHORIZATION": bearer_token(user), "HTTP_X_SENTINEL_WORKSPACE": slug}
        if method == "get":
            return self.client.get(path, data, **headers)
        return getattr(self.client, method)(path, data or None, format="json", **headers)

    def code(self, response):
        try:
            if not response.content:
                return None  # 204 No Content: the change went through.
            return response.json().get("error", {}).get("code")
        except (ValueError, AttributeError):
            return None


class PermissionTableTests(RoleFixtures):
    """Every state-changing endpoint, called by every role: allowed roles pass the role check, others get 403."""

    def endpoints(self):
        key = IngestionKey.issue(self.acme)[0]
        return {
            "incident.change_status": ("post", f"/api/incidents/v1/{self.incident.pk}/status/",
                                       {"environment": "production", "service": "*", "status": "investigating"}),
            "incident.request_analysis": ("post", f"/api/incidents/v1/{self.incident.pk}/analyze/", {"environment": "production", "service": "*"}),
            "key.manage": ("post", "/api/workspaces/v1/keys/", {"label": "ci"}),
            "key.manage/revoke": ("post", f"/api/workspaces/v1/keys/{key.pk}/revoke/", {}),
            "member.manage": ("post", "/api/workspaces/v1/members/", {"role": "viewer"}),
            "member.manage/list": ("get", "/api/workspaces/v1/members/", {}),
            "workspace.rename": ("patch", "/api/workspaces/v1/current/", {"name": "Acme Inc"}),
            "workspace.reset": ("post", "/api/workspaces/v1/current/reset/", {}),
            "audit.read": ("get", "/api/audit/v1/", {}),
            "audit.export": ("get", "/api/audit/v1/export/", {"start": "2026-01-01T00:00:00Z", "end": "2026-02-01T00:00:00Z"}),
            "audit.set_retention": ("patch", "/api/workspaces/v1/current/", {"audit_retention_days": 400}),
            "service_map.manage": ("put", "/api/workspaces/v1/service-map/", {"services": [{"service": "web", "depends_on": []}]}),
            "notifications.manage": ("delete", "/api/notifications/v1/channels/00000000-0000-4000-8000-000000000000/", {}),
            "sso.manage": ("delete", "/api/workspaces/v1/sso/", {}),
        }

    def test_table_holds_the_approved_rights(self):
        self.assertEqual({action: set(roles) for action, roles in ACTIONS.items()}, {
            "incident.change_status": {"owner", "admin", "operator"},
            "incident.request_analysis": {"owner", "admin", "operator"},
            "key.manage": {"owner", "admin"},
            "member.manage": {"owner", "admin"},
            "workspace.rename": {"owner", "admin"},
            "workspace.reset": {"owner"},
            "audit.read": {"owner", "admin"},
            "audit.export": {"owner"},
            "audit.set_retention": {"owner"},
            "service_map.manage": {"owner", "admin"},
            "notifications.manage": {"owner", "admin"},
            "sso.manage": {"owner"},
        })

    def test_every_role_on_every_endpoint(self):
        for name, (method, path, data) in self.endpoints().items():
            action = name.split("/")[0]
            for role in ROLES:
                with self.subTest(endpoint=name, role=role):
                    response = self.call(method, path, self.users[role], **data)
                    if role in ACTIONS[action]:
                        self.assertNotEqual(self.code(response), "workspace_role_forbidden")
                        self.assertLess(response.status_code, 500)
                    else:
                        self.assertEqual(response.status_code, 403)
                        self.assertEqual(self.code(response), "workspace_role_forbidden")

    def test_viewer_changes_nothing_and_writes_no_audit_entry(self):
        endpoints = self.endpoints()
        before = (AuditEntry.objects.count(), IngestionKey.objects.count(), Incident.all_workspaces.get(pk=self.incident.pk).status)
        for name, (method, path, data) in endpoints.items():
            if method != "get":
                self.call(method, path, self.users["viewer"], **data)
        after = (AuditEntry.objects.count(), IngestionKey.objects.count(), Incident.all_workspaces.get(pk=self.incident.pk).status)
        self.assertEqual(before, after)

    def test_current_workspace_lists_the_callers_permissions(self):
        viewer = self.call("get", "/api/workspaces/v1/current/", self.users["viewer"]).json()
        self.assertEqual((viewer["role"], viewer["permissions"]), ("viewer", []))
        owner = self.call("get", "/api/workspaces/v1/current/", self.users["owner"]).json()
        self.assertEqual(owner["permissions"], sorted(ACTIONS))
        self.assertEqual(owner["audit_retention_days"], 365)
        admin = self.call("get", "/api/workspaces/v1/current/", self.users["admin"]).json()
        self.assertNotIn("workspace.reset", admin["permissions"])
        self.assertIn("member.manage", admin["permissions"])

    def test_superuser_passes_every_action(self):
        superuser = create_superuser()
        permissions = self.call("get", "/api/workspaces/v1/current/", superuser).json()["permissions"]
        self.assertEqual(permissions, sorted(ACTIONS))

    def test_another_projects_records_stay_not_found(self):
        response = self.call("post", f"/api/incidents/v1/{self.incident.pk}/status/", self.outsider, slug="other",
                             environment="production", service="*", status="investigating")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.call("get", "/api/audit/v1/", self.outsider, slug="acme").status_code, 404)


class MemberTests(RoleFixtures):
    def member(self, role):
        return WorkspaceMembership.objects.get(workspace=self.acme, user=self.users[role])

    def test_admin_cannot_touch_owners_grant_owner_or_change_itself(self):
        admin = self.users["admin"]
        self.assertEqual(self.code(self.call("patch", f"/api/workspaces/v1/members/{self.member('owner').pk}/", admin, role="viewer")), "member_owner_change_forbidden")
        self.assertEqual(self.code(self.call("patch", f"/api/workspaces/v1/members/{self.member('viewer').pk}/", admin, role="owner")), "member_owner_change_forbidden")
        self.assertEqual(self.code(self.call("patch", f"/api/workspaces/v1/members/{self.member('admin').pk}/", admin, role="viewer")), "member_self_change_forbidden")
        self.assertEqual(self.code(self.call("delete", f"/api/workspaces/v1/members/{self.member('owner').pk}/", admin)), "member_owner_change_forbidden")
        self.assertEqual(self.code(self.call("post", "/api/workspaces/v1/members/", admin, role="owner")), "member_owner_change_forbidden")
        response = self.call("patch", f"/api/workspaces/v1/members/{self.member('operator').pk}/", admin, role="viewer")
        self.assertEqual(response.json()["member"]["role"], "viewer")
        self.assertEqual(self.call("delete", f"/api/workspaces/v1/members/{self.member('viewer').pk}/", admin).status_code, 204)

    def test_last_owner_cannot_be_demoted_or_removed(self):
        owner = self.users["owner"]
        membership = self.member("owner")
        self.assertEqual(self.code(self.call("patch", f"/api/workspaces/v1/members/{membership.pk}/", owner, role="admin")), "workspace_last_owner")
        self.assertEqual(self.code(self.call("delete", f"/api/workspaces/v1/members/{membership.pk}/", owner)), "workspace_last_owner")
        self.call("patch", f"/api/workspaces/v1/members/{self.member('admin').pk}/", owner, role="owner")
        self.assertEqual(self.call("delete", f"/api/workspaces/v1/members/{membership.pk}/", owner).status_code, 204)

    def test_removed_member_loses_access_at_the_next_request(self):
        viewer = self.users["viewer"]
        self.assertEqual(self.call("get", "/api/workspaces/v1/current/", viewer).status_code, 200)
        self.call("delete", f"/api/workspaces/v1/members/{self.member('viewer').pk}/", self.users["owner"])
        self.assertIn(self.call("get", "/api/workspaces/v1/current/", viewer).status_code, (401, 403, 404))

    def test_invitation_is_hashed_single_use_and_bound_to_its_project_and_role(self):
        response = self.call("post", "/api/workspaces/v1/members/", self.users["admin"], role="viewer")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response["Cache-Control"], "no-store")
        token = response.json()["token"]
        invitation = WorkspaceInvitation.objects.get()
        self.assertNotIn(token.split("_", 1)[1], invitation.token_hash)
        self.assertEqual(len(invitation.token_hash), 64)
        joined = self.call("post", "/api/workspaces/v1/invitations/accept/", self.outsider, slug="other", token=token).json()
        self.assertEqual(joined, {"schema_version": "members.v1", "workspace": {"slug": "acme", "name": "Acme"}, "role": "viewer"})
        self.assertTrue(WorkspaceMembership.objects.filter(workspace=self.acme, user=self.outsider, role="viewer").exists())
        again = self.call("post", "/api/workspaces/v1/invitations/accept/", self.users["owner"], token=token)
        self.assertEqual((again.status_code, self.code(again)), (409, "invitation_accepted"))

    def test_expired_revoked_and_unknown_tokens_are_refused(self):
        invitation, token = WorkspaceInvitation.issue(self.acme, role="operator")
        invitation.expires_at = timezone.now() - timedelta(seconds=1)
        invitation.save()
        self.assertEqual(self.code(self.call("post", "/api/workspaces/v1/invitations/accept/", self.outsider, slug="other", token=token)), "invitation_expired")
        invitation, token = WorkspaceInvitation.issue(self.acme, role="operator")
        self.call("post", f"/api/workspaces/v1/invitations/{invitation.pk}/revoke/", self.users["owner"])
        self.assertEqual(self.code(self.call("post", "/api/workspaces/v1/invitations/accept/", self.outsider, slug="other", token=token)), "invitation_revoked")
        for bad in ("sntinv_nope", "snt_abc_def", "garbage"):
            self.assertEqual(self.call("post", "/api/workspaces/v1/invitations/accept/", self.outsider, slug="other", token=bad).status_code, 404)

    def test_existing_member_cannot_accept_and_demo_members_stay_read_only(self):
        _invitation, token = WorkspaceInvitation.issue(self.acme, role="admin")
        self.assertEqual(self.code(self.call("post", "/api/workspaces/v1/invitations/accept/", self.users["viewer"], token=token)), "workspace_member_exists")
        demo_owner = get_user_model().objects.create_user(username="d@demo.test", password="unused-Password-123")
        WorkspaceMembership.objects.create(user=demo_owner, workspace=demo_workspace(), role="owner")
        self.assertEqual(self.code(self.call("post", "/api/workspaces/v1/members/", demo_owner, slug="demo", role="viewer")), "demo_workspace_readonly")

    def test_member_list_shows_members_and_open_invitations_only(self):
        WorkspaceInvitation.issue(self.acme, role="viewer")
        used, _token = WorkspaceInvitation.issue(self.acme, role="viewer")
        used.accepted_at = timezone.now()
        used.save()
        listed = self.call("get", "/api/workspaces/v1/members/", self.users["owner"]).json()
        self.assertEqual(sorted(item["role"] for item in listed["results"]), sorted(ROLES))
        self.assertEqual(len(listed["invitations"]), 1)
        self.assertNotIn("token", json.dumps(listed))


class AuditTrailTests(RoleFixtures):
    def actions(self):
        return list(AuditEntry.objects.filter(workspace=self.acme).order_by("occurred_at").values_list("action", flat=True))

    def test_each_change_writes_one_entry_with_actor_and_request_id(self):
        owner = self.users["owner"]
        created = self.call("post", "/api/workspaces/v1/keys/", owner, label="ci")
        token = created.json()["token"]
        self.call("post", f"/api/workspaces/v1/keys/{created.json()['key']['id']}/revoke/", owner)
        self.call("post", f"/api/workspaces/v1/keys/{created.json()['key']['id']}/revoke/", owner)  # already revoked: no entry
        self.client.patch("/api/workspaces/v1/current/", {"name": "Acme Inc"}, format="json",
                          HTTP_AUTHORIZATION=bearer_token(owner), HTTP_X_SENTINEL_WORKSPACE="acme", HTTP_X_REQUEST_ID="req-rename-0001")
        self.call("post", f"/api/incidents/v1/{self.incident.pk}/status/", self.users["operator"],
                  environment="production", service="*", status="investigating")
        self.call("patch", "/api/workspaces/v1/current/", owner, audit_retention_days=400)
        self.assertEqual(self.actions(), ["key.created", "key.revoked", "workspace.renamed", "incident.status_changed", "workspace.retention_changed"])
        rename = AuditEntry.objects.get(action="workspace.renamed")
        self.assertEqual((rename.actor_label, rename.correlation_id, rename.summary), ("owner@acme.test", "req-rename-0001", {"from": "Acme", "to": "Acme Inc"}))
        status = AuditEntry.objects.get(action="incident.status_changed")
        self.assertEqual((status.summary, status.target_id), ({"from": "open", "to": "investigating"}, str(self.incident.pk)))
        dump = json.dumps(list(AuditEntry.objects.values("summary", "target_id", "actor_label")))
        self.assertNotIn(token, dump)
        self.assertNotIn(token.rsplit("_", 1)[1], dump)

    def test_failed_change_writes_nothing(self):
        self.call("patch", "/api/workspaces/v1/current/", self.users["owner"], name="")
        self.call("patch", "/api/workspaces/v1/current/", self.users["owner"], audit_retention_days=10)
        self.call("post", f"/api/incidents/v1/{self.incident.pk}/status/", self.users["owner"],
                  environment="production", service="*", status="nonsense")
        self.assertEqual(self.actions(), [])
        with patch("sentinel.views.workspaces.WorkspaceService.objects.filter", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                self.call("post", "/api/workspaces/v1/current/reset/", self.users["owner"])
        self.assertEqual(self.actions(), [])

    def test_writer_refuses_unknown_actions_keys_and_values(self):
        with self.assertRaises(AuditSummaryRejected):
            record("key.created", workspace=self.acme, summary={"token": "snt_x_y"})
        with self.assertRaises(AuditSummaryRejected):
            record("made.up", workspace=self.acme)
        with self.assertRaises(AuditSummaryRejected):
            record("key.created", workspace=self.acme, summary={"label": {"nested": 1}})
        with self.assertRaises(AuditSummaryRejected):
            record("account.signed_in", workspace=self.acme)
        with self.assertRaises(AuditSummaryRejected):
            record("key.created", workspace=None)
        self.assertNotIn("token", {key for keys in SUMMARY_KEYS.values() for key in keys})
        self.assertNotIn("password", {key for keys in SUMMARY_KEYS.values() for key in keys})

    def test_reading_is_scoped_filtered_and_paged(self):
        for index in range(3):
            record("key.revoked", workspace=self.acme, summary={"prefix": f"p{index}"})
        record("key.revoked", workspace=self.other, summary={"prefix": "elsewhere"})
        record("account.signed_in")
        page = self.call("get", "/api/audit/v1/", self.users["admin"], page_size=2).json()
        self.assertEqual((len(page["results"]), page["has_next"]), (2, True))
        self.assertEqual(page["results"][0]["summary"], {"prefix": "p2"})
        everything = self.call("get", "/api/audit/v1/", self.users["owner"], action="key.").json()["results"]
        self.assertEqual(len(everything), 3)
        self.assertEqual(self.call("get", "/api/audit/v1/", self.users["owner"], action="member.").json()["results"], [])
        self.assertEqual(self.code(self.call("get", "/api/audit/v1/", self.users["owner"], scope="account")), "workspace_role_forbidden")
        accounts = self.call("get", "/api/audit/v1/", create_superuser(), scope="account").json()["results"]
        self.assertEqual([item["action"] for item in accounts], ["account.signed_in"])

    def test_export_needs_owner_and_enterprise_and_quotes_formulas(self):
        record("key.created", workspace=self.acme, summary={"prefix": "abc", "label": "=HYPERLINK(1)"})
        params = {"start": (timezone.now() - timedelta(days=1)).isoformat(), "end": (timezone.now() + timedelta(minutes=1)).isoformat()}
        response = self.call("get", "/api/audit/v1/export/", self.users["owner"], **params)
        self.assertEqual(response.status_code, 200, getattr(response, "data", None))
        body = b"".join(response.streaming_content).decode()
        self.assertIn("occurred_at,actor,action", body)
        self.assertIn("key.created", body)
        self.assertNotIn(",=HYPERLINK", body)
        lines = self.call("get", "/api/audit/v1/export/", self.users["owner"], file_format="jsonl", **params)
        rows = [json.loads(line) for line in b"".join(lines.streaming_content).decode().splitlines()]
        self.assertEqual(rows[0]["summary"]["label"], "=HYPERLINK(1)")
        self.assertEqual(self.code(self.call("get", "/api/audit/v1/export/", self.users["owner"], start=params["start"], end=params["start"])), "validation_failed")
        self.acme.plan = Workspace.Plan.PREMIUM
        self.acme.save()
        self.assertEqual(self.code(self.call("get", "/api/audit/v1/export/", self.users["owner"], **params)), "plan_feature_unavailable")

    def test_retention_deletes_only_older_entries_per_project(self):
        now = timezone.now()
        self.acme.audit_retention_days = 90
        self.acme.save()
        old = record("key.revoked", workspace=self.acme, summary={"prefix": "old"})
        kept = record("key.revoked", workspace=self.acme, summary={"prefix": "new"})
        other_old = record("key.revoked", workspace=self.other, summary={"prefix": "other"})
        account_old = record("account.signed_in")
        AuditEntry.objects.filter(pk=old.pk).update(occurred_at=now - timedelta(days=91))
        AuditEntry.objects.filter(pk=other_old.pk).update(occurred_at=now - timedelta(days=91))  # other keeps 365 days
        AuditEntry.objects.filter(pk=account_old.pk).update(occurred_at=now - timedelta(days=366))
        self.assertEqual(purge_expired_entries(now), 2)
        self.assertEqual(set(AuditEntry.objects.values_list("pk", flat=True)), {kept.pk, other_old.pk})

    def test_account_events(self):
        self.client.post("/api/auth/login/", {"identifier": "owner@acme.test", "password": "wrong-Password-1"}, format="json")
        self.client.post("/api/auth/login/", {"identifier": "owner@acme.test", "password": "unused-Password-123"}, format="json")
        failed = AuditEntry.objects.get(action="account.sign_in_failed")
        self.assertIsNone(failed.workspace)
        self.assertNotIn("owner@acme.test", json.dumps(failed.summary))
        self.assertEqual(len(failed.summary["username_hash"]), 32)
        signed_in = AuditEntry.objects.get(action="account.signed_in")
        self.assertEqual((signed_in.workspace, signed_in.actor_label), (None, "owner@acme.test"))
