"""Saved incident views, incident owner and profile (spec dashboard-saved-views-and-ownership)."""

from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.exceptions import APIException, NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .. import audit
from ..auth.permissions import ACTIONS, IsDashboardUser, require
from ..incidents.correlation import transition_incident
from ..models import SAVED_VIEW_LIMIT, Incident, IncidentTimelineEvent, SavedView, UserProfile, WorkspaceMembership
from ..serializers.people import IncidentOwnerSerializer, ProfileSerializer, SavedViewSerializer
from ..workspaces.resolution import WorkspaceScopedView
from .incidents import IncidentScopedView, _incident_data


class Rejected(APIException):
    """A well-formed request this person cannot make; the code says why."""

    status_code = 400
    default_detail = "request_rejected"


def _view_data(view: SavedView) -> dict:
    return {"id": str(view.pk), "name": view.name, "filter": view.filter, "created_at": view.created_at, "updated_at": view.updated_at}


class SavedViewListView(WorkspaceScopedView):
    """The caller's own views in the active workspace. Nobody else's are ever listed."""

    permission_classes = [IsDashboardUser]

    def get(self, request):
        views = SavedView.objects.filter(workspace=request.workspace, user=request.user).order_by("created_at", "id")
        return Response({"schema_version": "saved-views.v1", "results": [_view_data(item) for item in views]})

    def post(self, request):
        serializer = SavedViewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            mine = SavedView.objects.select_for_update().filter(workspace=request.workspace, user=request.user)
            if mine.count() >= SAVED_VIEW_LIMIT:
                raise Rejected("saved_view_limit_reached")
            try:
                with transaction.atomic():
                    view = SavedView.objects.create(workspace=request.workspace, user=request.user, **serializer.validated_data)
            except IntegrityError as error:
                raise Rejected("saved_view_name_taken") from error
        return Response({"schema_version": "saved-views.v1", "view": _view_data(view)}, status=status.HTTP_201_CREATED)


class SavedViewDetailView(WorkspaceScopedView):
    permission_classes = [IsDashboardUser]

    def mine(self, request, view_id):
        view = SavedView.objects.filter(pk=view_id, workspace=request.workspace, user=request.user).first()
        if view is None:
            raise NotFound("saved_view_not_found")
        return view

    def put(self, request, view_id):
        view = self.mine(request, view_id)
        serializer = SavedViewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        view.name = serializer.validated_data["name"]
        view.filter = serializer.validated_data["filter"]
        try:
            with transaction.atomic():
                view.save(update_fields=("name", "filter", "updated_at"))
        except IntegrityError as error:
            raise Rejected("saved_view_name_taken") from error
        return Response({"schema_version": "saved-views.v1", "view": _view_data(view)})

    def delete(self, request, view_id):
        self.mine(request, view_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


def owner_candidates(request) -> list[dict]:
    """People who may handle an incident here: members whose role may change status, plus the caller."""

    roles = ACTIONS["incident.change_status"]
    members = WorkspaceMembership.objects.filter(workspace=request.workspace, role__in=roles).select_related("user").order_by("user__first_name", "user__username")
    people = {item.user.pk: item.user for item in members}
    people.setdefault(request.user.pk, request.user)
    return [{"id": user.pk, "name": user.get_full_name() or user.get_username(), "is_self": user.pk == request.user.pk} for user in people.values()]


class IncidentOwnerCandidatesView(WorkspaceScopedView):
    permission_classes = [IsDashboardUser]

    def get(self, request):
        require(request, "incident.change_status")
        return Response({"schema_version": "incident-owners.v1", "results": owner_candidates(request)})


class IncidentOwnerView(IncidentScopedView):
    """Sets or clears an incident's owner. Taking an open incident also moves it to investigating."""

    def put(self, request, incident_id):
        require(request, "incident.change_status")
        serializer = IncidentOwnerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        incident = self.scoped_incident(request, incident_id, body=True)
        wanted = serializer.validated_data["owner"]
        allowed = {item["id"] for item in owner_candidates(request)}
        owner_id = request.user.pk if wanted == "me" else wanted
        if owner_id is not None and owner_id not in allowed:
            raise Rejected("incident_owner_not_member")
        with transaction.atomic():
            incident = Incident.objects.select_for_update().get(pk=incident.pk)
            previous = incident.owner_id
            if previous != owner_id:
                incident.owner_id = owner_id
                incident.save(update_fields=("owner", "updated_at"))
                IncidentTimelineEvent.objects.create(
                    incident=incident, event_type="owner_changed", occurred_at=incident.updated_at,
                    actor=str(request.user.pk)[:96], details={"from": previous, "to": owner_id},
                )
                audit.record("incident.owner_changed", actor=request.user, workspace=request.workspace, target=incident,
                             summary={"from": previous, "to": owner_id})
            if wanted == "me" and incident.status == Incident.Status.OPEN:
                incident = transition_incident(incident, Incident.Status.INVESTIGATING, str(request.user.pk))
                audit.record("incident.status_changed", actor=request.user, workspace=request.workspace, target=incident,
                             summary={"from": Incident.Status.OPEN, "to": incident.status})
        incident.refresh_from_db()
        return Response({"schema_version": "incidents.v1", "incident": _incident_data(incident, detail=True, language=self.language)})


def _profile_data(user) -> dict:
    profile = UserProfile.objects.filter(user=user).first()
    return {
        "schema_version": "profile.v1",
        "id": user.pk, "name": user.get_full_name(), "username": user.get_username(), "email": user.email,
        "language": profile.language if profile else UserProfile.Language.TR,
        "theme": profile.theme if profile else UserProfile.Theme.LIGHT,
    }


class ProfileView(APIView):
    """The signed-in person's own name, language and theme. Email and username are read-only."""

    permission_classes = [IsAuthenticated, IsDashboardUser]

    def get(self, request):
        return Response(_profile_data(request.user))

    def patch(self, request):
        serializer = ProfileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        with transaction.atomic():
            if "name" in data:
                request.user.first_name = data["name"]
                request.user.last_name = ""
                request.user.save(update_fields=("first_name", "last_name"))
            preferences = {key: data[key] for key in ("language", "theme") if key in data}
            if preferences:
                UserProfile.objects.update_or_create(user=request.user, defaults=preferences)
            audit.record("account.profile_updated", actor=request.user, summary={"fields": ",".join(sorted(data))})
        return Response(_profile_data(request.user))
