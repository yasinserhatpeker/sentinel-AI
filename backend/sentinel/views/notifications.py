"""Notification channels (Slack, Teams), the caller's inbox and their personal settings.

Spec incident-notifications. A channel's webhook URL goes in once and never comes back out.
Inbox and preference rows are always filtered by the caller and the selected project.
"""

from __future__ import annotations

from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException, NotFound
from rest_framework.response import Response

from .. import audit
from ..auth.permissions import IsDashboardUser, require
from ..models import (
    CHANNEL_LIMIT,
    Incident,
    NotificationChannel,
    NotificationPreference,
    UserNotification,
)
from ..notifications import channels as rules
from ..notifications.dispatch import DEFAULT_PREFERENCE, preference_for, send_test
from ..workspaces.resolution import WorkspaceScopedView

INBOX_PAGE_SIZE = 50
READ_IDS_MAX = 200


class NotificationRejected(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "notification_invalid"
    default_code = "notification_invalid"


class NotificationsUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "notifications_unavailable"
    default_code = "notifications_unavailable"


def _last_delivery(channel: NotificationChannel) -> dict | None:
    row = channel.deliveries.order_by("-created_at").first()
    if row is None:
        return None
    return {"status": row.status, "event": row.event, "at": row.finished_at or row.created_at, "error_code": row.error_code}


def _channel_data(channel: NotificationChannel) -> dict:
    return {
        "id": str(channel.pk), "kind": channel.kind, "name": channel.name, "url_hint": channel.url_hint,
        "events": channel.events, "min_severity": channel.min_severity, "language": channel.language,
        "enabled": channel.enabled, "last_delivery": _last_delivery(channel),
        "created_at": channel.created_at, "updated_at": channel.updated_at,
    }


def _audit_summary(channel: NotificationChannel) -> dict:
    # Never the URL or its hint: only what the channel is and what it wants.
    return {"kind": channel.kind, "name": channel.name, "events": ",".join(channel.events),
            "min_severity": channel.min_severity, "enabled": channel.enabled}


def _apply(channel: NotificationChannel, data: dict, *, creating: bool) -> None:
    try:
        if creating or "kind" in data:
            if not creating and data.get("kind") != channel.kind:
                raise rules.ChannelInvalid("notification_kind_invalid")
            if data.get("kind") not in NotificationChannel.Kind.values:
                raise rules.ChannelInvalid("notification_kind_invalid")
            channel.kind = data["kind"]
        if creating or "name" in data:
            channel.name = rules.validate_name(data.get("name"))
        if creating or "url" in data:
            url = rules.validate_url(channel.kind, data.get("url"))
            channel.url_encrypted = rules.encrypt_url(url)
            channel.url_hint = rules.url_hint(url)
        if creating or "events" in data:
            channel.events = rules.validate_events(data.get("events", list(DEFAULT_PREFERENCE["events"])) if creating else data["events"])
        if creating or "min_severity" in data:
            channel.min_severity = rules.validate_severity(data.get("min_severity", "warning"))
        if creating or "language" in data:
            language = data.get("language", "tr")
            if language not in NotificationChannel.Language.values:
                raise rules.ChannelInvalid("notification_language_invalid")
            channel.language = language
        if "enabled" in data:
            if not isinstance(data["enabled"], bool):
                raise rules.ChannelInvalid("notification_enabled_invalid")
            channel.enabled = data["enabled"]
    except rules.ChannelInvalid as error:
        raise NotificationRejected(str(error)) from error
    except rules.NotificationsUnavailable as error:
        raise NotificationsUnavailable() from error


class ChannelListView(WorkspaceScopedView):
    permission_classes = [IsDashboardUser]

    def get(self, request):
        channels = NotificationChannel.objects.filter(workspace=request.workspace).prefetch_related("deliveries")
        return Response({"results": [_channel_data(item) for item in channels]})

    def post(self, request):
        require(request, "notifications.manage")
        with transaction.atomic():
            if NotificationChannel.objects.select_for_update().filter(workspace=request.workspace).count() >= CHANNEL_LIMIT:
                raise NotificationRejected("notification_channel_limit")
            channel = NotificationChannel(workspace=request.workspace, created_by=request.user)
            _apply(channel, request.data if isinstance(request.data, dict) else {}, creating=True)
            channel.save()
            audit.record("notification.channel_created", actor=request.user, workspace=request.workspace,
                         target=channel, target_type="notification_channel", summary=_audit_summary(channel))
        return Response(_channel_data(channel), status=status.HTTP_201_CREATED)


class ChannelDetailView(WorkspaceScopedView):
    permission_classes = [IsDashboardUser]

    def _channel(self, request, channel_id, *, lock: bool = False) -> NotificationChannel:
        queryset = NotificationChannel.objects.filter(workspace=request.workspace, pk=channel_id)
        channel = (queryset.select_for_update() if lock else queryset).first()
        if channel is None:
            raise NotFound("notification_channel_not_found")
        return channel

    def patch(self, request, channel_id):
        require(request, "notifications.manage")
        with transaction.atomic():
            channel = self._channel(request, channel_id, lock=True)
            _apply(channel, request.data if isinstance(request.data, dict) else {}, creating=False)
            channel.save()
            audit.record("notification.channel_updated", actor=request.user, workspace=request.workspace,
                         target=channel, target_type="notification_channel", summary=_audit_summary(channel))
        return Response(_channel_data(channel))

    def delete(self, request, channel_id):
        require(request, "notifications.manage")
        with transaction.atomic():
            channel = self._channel(request, channel_id, lock=True)
            audit.record("notification.channel_deleted", actor=request.user, workspace=request.workspace,
                         target=channel, target_type="notification_channel", summary=_audit_summary(channel))
            channel.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChannelTestView(ChannelDetailView):
    def post(self, request, channel_id):
        require(request, "notifications.manage")
        channel = self._channel(request, channel_id)
        result = send_test(channel)
        audit.record("notification.channel_tested", actor=request.user, workspace=request.workspace,
                     target=channel, target_type="notification_channel",
                     summary={"kind": channel.kind, "name": channel.name, "status": result["status"], "error_code": result["error_code"]})
        return Response(result)


def _inbox(request):
    return UserNotification.objects.filter(workspace=request.workspace, user=request.user)


class InboxView(WorkspaceScopedView):
    permission_classes = [IsDashboardUser]

    def get(self, request):
        rows = _inbox(request).order_by("-created_at", "-id")
        if request.query_params.get("unread") == "1":
            rows = rows.filter(read_at__isnull=True)
        before = request.query_params.get("before")
        if before:
            anchor = _inbox(request).filter(pk=before).values_list("created_at", flat=True).first()
            if anchor is None:
                raise NotificationRejected("notification_cursor_invalid")
            rows = rows.filter(created_at__lt=anchor)
        page = list(rows[: INBOX_PAGE_SIZE + 1])
        incidents = {
            item.pk: item for item in Incident.all_workspaces.filter(workspace=request.workspace, pk__in=[row.incident_id for row in page])
        }
        results = []
        for row in page[:INBOX_PAGE_SIZE]:
            incident = incidents.get(row.incident_id)
            results.append({
                "id": str(row.pk), "incident_id": str(row.incident_id), "event": row.event, "severity": row.severity,
                "root_service": incident.root_service if incident else None,
                "incident_status": incident.status if incident else None,
                "created_at": row.created_at, "read_at": row.read_at,
            })
        next_before = results[-1]["id"] if len(page) > INBOX_PAGE_SIZE else None
        return Response({"results": results, "next_before": next_before})


class InboxUnreadCountView(WorkspaceScopedView):
    permission_classes = [IsDashboardUser]

    def get(self, request):
        return Response({"count": _inbox(request).filter(read_at__isnull=True).count()})


class InboxReadView(WorkspaceScopedView):
    permission_classes = [IsDashboardUser]

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        rows = _inbox(request).filter(read_at__isnull=True)
        if data.get("all") is True:
            pass
        else:
            ids = data.get("ids")
            if not isinstance(ids, list) or not ids or len(ids) > READ_IDS_MAX or not all(isinstance(item, str) for item in ids):
                raise NotificationRejected("notification_ids_invalid")
            try:
                rows = rows.filter(pk__in=ids)
                marked = rows.update(read_at=timezone.now())
            except Exception as error:  # A malformed UUID is the caller's mistake, not ours.
                raise NotificationRejected("notification_ids_invalid") from error
            return Response({"marked": marked})
        return Response({"marked": rows.update(read_at=timezone.now())})


class PreferenceView(WorkspaceScopedView):
    permission_classes = [IsDashboardUser]

    def get(self, request):
        return Response(preference_for(request.workspace, request.user))

    def put(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        try:
            if not isinstance(data.get("in_app_enabled"), bool):
                raise rules.ChannelInvalid("notification_enabled_invalid")
            events = rules.validate_events(data.get("events"))
            severity = rules.validate_severity(data.get("min_severity"))
        except rules.ChannelInvalid as error:
            raise NotificationRejected(str(error)) from error
        NotificationPreference.objects.update_or_create(
            workspace=request.workspace, user=request.user,
            defaults={"in_app_enabled": data["in_app_enabled"], "events": events, "min_severity": severity},
        )
        return Response(preference_for(request.workspace, request.user))
