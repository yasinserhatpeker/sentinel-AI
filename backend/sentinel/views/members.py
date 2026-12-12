"""Project members: list, invite by one-time link, change role, remove; accept an invitation."""

import logging

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.exceptions import APIException, NotFound, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .. import audit
from ..auth.permissions import ADMIN, OWNER, SUPERUSER, IsDashboardUser, require, workspace_role
from ..models import Incident, NotificationPreference, SavedView, UserNotification, WorkspaceInvitation, WorkspaceMembership, hash_invitation_token
from ..models.workspaces import INVITATION_TOKEN_PREFIX
from ..workspaces.resolution import WorkspaceScopedView
from ..workspaces.scope import DEMO_WORKSPACE_SLUG

logger = logging.getLogger(__name__)
ROLES = [choice for choice, _label in WorkspaceMembership.Role.choices]


class MemberConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "member_conflict"
    default_code = "member_conflict"


class RoleSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=ROLES)


class AcceptSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=128, trim_whitespace=True)


def _member_data(membership: WorkspaceMembership, request) -> dict:
    user = membership.user
    return {
        "id": membership.pk, "username": user.get_username(), "email": user.email, "name": user.get_full_name(),
        "role": membership.role, "joined_at": membership.created_at, "is_self": user.pk == request.user.pk,
    }


def _invitation_data(invitation: WorkspaceInvitation) -> dict:
    return {
        "id": str(invitation.pk), "role": invitation.role, "created_at": invitation.created_at,
        "expires_at": invitation.expires_at, "state": invitation.state,
    }


def _require_members(request) -> None:
    require(request, "member.manage")
    if request.workspace.slug == DEMO_WORKSPACE_SLUG and workspace_role(request) != SUPERUSER:
        raise PermissionDenied("demo_workspace_readonly")


def _may_grant(actor_role: str, role: str) -> bool:
    """Owners (and the superuser) grant any role; admins never grant owner."""

    return actor_role in (OWNER, SUPERUSER) or (actor_role == ADMIN and role != OWNER)


def check_member_change(request, target: WorkspaceMembership, new_role: str | None, owners: int) -> None:
    """Owner invariants for a role change (``new_role``) or a removal (``None``).

    An admin cannot touch an owner, grant owner or change their own membership; a project
    always keeps at least one owner.
    """

    actor_role = workspace_role(request)
    if actor_role == ADMIN:
        if target.user_id == request.user.pk:
            raise PermissionDenied("member_self_change_forbidden")
        if target.role == OWNER or new_role == OWNER:
            raise PermissionDenied("member_owner_change_forbidden")
    if new_role is not None and not _may_grant(actor_role, new_role):
        raise PermissionDenied("member_owner_change_forbidden")
    if target.role == OWNER and new_role != OWNER and owners <= 1:
        raise MemberConflict("workspace_last_owner")


class MemberListCreateView(WorkspaceScopedView):
    """GET lists members and open invitations; POST creates an invitation and returns its token once."""

    permission_classes = [IsDashboardUser]

    def get(self, request):
        _require_members(request)
        members = WorkspaceMembership.objects.filter(workspace=request.workspace).select_related("user")
        invitations = [item for item in WorkspaceInvitation.objects.filter(workspace=request.workspace) if item.state == "open"]
        return Response({
            "schema_version": "members.v1",
            "results": [_member_data(item, request) for item in members],
            "invitations": [_invitation_data(item) for item in invitations],
        })

    def post(self, request):
        _require_members(request)
        serializer = RoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        role = serializer.validated_data["role"]
        if not _may_grant(workspace_role(request), role):
            raise PermissionDenied("member_owner_change_forbidden")
        with transaction.atomic():
            invitation, token = WorkspaceInvitation.issue(request.workspace, role=role, created_by=request.user)
            audit.record("member.invited", actor=request.user, workspace=request.workspace, target=invitation,
                         summary={"role": role})
        logger.info("member_invited workspace=%s role=%s user=%s", request.workspace.slug, role, request.user.pk)
        response = Response({"schema_version": "members.v1", "invitation": _invitation_data(invitation), "token": token},
                            status=status.HTTP_201_CREATED)
        response["Cache-Control"] = "no-store"
        return response


class MemberDetailView(WorkspaceScopedView):
    """PATCH changes a member's role; DELETE removes them. Owner invariants apply to both."""

    permission_classes = [IsDashboardUser]

    def _locked(self, request, member_id):
        memberships = list(WorkspaceMembership.objects.select_for_update().filter(workspace=request.workspace).select_related("user"))
        target = next((item for item in memberships if item.pk == member_id), None)
        if target is None:
            raise NotFound("member_not_found")
        return target, sum(1 for item in memberships if item.role == OWNER)

    def patch(self, request, member_id):
        _require_members(request)
        serializer = RoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        role = serializer.validated_data["role"]
        with transaction.atomic():
            target, owners = self._locked(request, member_id)
            check_member_change(request, target, role, owners)
            previous = target.role
            if previous != role:
                target.role = role
                target.save(update_fields=("role",))
                audit.record("member.role_changed", actor=request.user, workspace=request.workspace, target=target,
                             target_type="membership", summary={"username": target.user.get_username(), "from": previous, "to": role})
        return Response({"schema_version": "members.v1", "member": _member_data(target, request)})

    def delete(self, request, member_id):
        _require_members(request)
        with transaction.atomic():
            target, owners = self._locked(request, member_id)
            check_member_change(request, target, None, owners)
            audit.record("member.removed", actor=request.user, workspace=request.workspace, target=target,
                         target_type="membership", summary={"username": target.user.get_username(), "role": target.role})
            UserNotification.objects.filter(workspace=request.workspace, user=target.user).delete()
            NotificationPreference.objects.filter(workspace=request.workspace, user=target.user).delete()
            # A person who leaves stops owning this workspace's incidents (spec dashboard-saved-views-and-ownership).
            Incident.objects.filter(workspace=request.workspace, owner=target.user).update(owner=None)
            SavedView.objects.filter(workspace=request.workspace, user=target.user).delete()
            target.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class InvitationRevokeView(WorkspaceScopedView):
    permission_classes = [IsDashboardUser]

    def post(self, request, invitation_id):
        _require_members(request)
        with transaction.atomic():
            invitation = WorkspaceInvitation.objects.select_for_update().filter(workspace=request.workspace, pk=invitation_id).first()
            if invitation is None:
                raise NotFound("invitation_not_found")
            if invitation.state == "open":
                invitation.revoked_at = timezone.now()
                invitation.save(update_fields=("revoked_at",))
                audit.record("member.invitation_revoked", actor=request.user, workspace=request.workspace,
                             target=invitation, summary={"role": invitation.role})
        return Response({"schema_version": "members.v1", "invitation": _invitation_data(invitation)})


class InvitationAcceptView(APIView):
    """Any signed-in user may accept a valid token; the project and role come from the invitation."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AcceptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token = serializer.validated_data["token"]
        prefix, _separator, secret = token.partition("_")
        if prefix != INVITATION_TOKEN_PREFIX or not secret:
            raise NotFound("invitation_not_found")
        with transaction.atomic():
            invitation = (WorkspaceInvitation.objects.select_for_update().select_related("workspace")
                          .filter(token_hash=hash_invitation_token(secret)).first())
            if invitation is None:
                raise NotFound("invitation_not_found")
            if invitation.state != "open":
                raise MemberConflict(f"invitation_{invitation.state}")
            if WorkspaceMembership.objects.filter(workspace=invitation.workspace, user=request.user).exists():
                raise MemberConflict("workspace_member_exists")
            WorkspaceMembership.objects.create(user=request.user, workspace=invitation.workspace, role=invitation.role)
            invitation.accepted_by = request.user
            invitation.accepted_at = timezone.now()
            invitation.save(update_fields=("accepted_by", "accepted_at"))
            audit.record("member.joined", actor=request.user, workspace=invitation.workspace, target=invitation,
                         summary={"role": invitation.role, "username": request.user.get_username()})
        workspace = invitation.workspace
        return Response({"schema_version": "members.v1", "workspace": {"slug": workspace.slug, "name": workspace.name}, "role": invitation.role})
