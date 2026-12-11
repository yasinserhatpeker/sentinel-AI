"""Fault targets of the demo project (spec demo-services-decoupling).

The demo system declares which of its services accept which faults, and where their
control endpoint is. The product keeps no list of its own.
"""

from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlsplit

from django.conf import settings
from django.db import transaction

from ..models import FaultExperiment, FaultTarget
from ..workspaces.scope import DEMO_WORKSPACE_SLUG

SERVICE_NAME = re.compile(r"^[a-z][a-z0-9_.-]{0,95}$")
MAX_TARGETS = 50
LOCAL_HOSTS = {"localhost", "host.docker.internal"}


class FaultTargetInvalid(ValueError):
    """The declared targets break a rule; the message is a stable error code."""


def _local(host: str) -> bool:
    if host in LOCAL_HOSTS or "." not in host:  # a Docker Compose service name
        return True
    try:
        return ipaddress.ip_address(host).is_loopback or ipaddress.ip_address(host).is_private
    except ValueError:
        return False


def validate_targets(entries) -> list[dict]:
    if not isinstance(entries, list) or len(entries) > MAX_TARGETS:
        raise FaultTargetInvalid("fault_targets_invalid")
    known_types = set(FaultExperiment.FaultType.values)
    normalised, seen = [], set()
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"service", "control_url", "fault_types"}:
            raise FaultTargetInvalid("fault_targets_invalid")
        service, url, types = entry["service"], entry["control_url"], entry["fault_types"]
        if not isinstance(service, str) or not SERVICE_NAME.fullmatch(service) or service in seen:
            raise FaultTargetInvalid("fault_target_service_invalid")
        parts = urlsplit(url) if isinstance(url, str) else None
        if parts is None or parts.scheme not in ("http", "https") or not parts.hostname or parts.query or parts.fragment or len(url) > 200:
            raise FaultTargetInvalid("fault_target_url_invalid")
        if not settings.FAULT_TARGET_ALLOW_REMOTE and not _local(parts.hostname):
            raise FaultTargetInvalid("fault_target_url_not_local")
        if not isinstance(types, list) or not types or any(item not in known_types for item in types) or len(set(types)) != len(types):
            raise FaultTargetInvalid("fault_target_types_invalid")
        seen.add(service)
        normalised.append({"service": service, "control_url": url.rstrip("/"), "fault_types": sorted(types)})
    return normalised


def replace_fault_targets(workspace, entries) -> int:
    """Replace the demo project's targets; any other project is refused."""

    if workspace.slug != DEMO_WORKSPACE_SLUG:
        raise FaultTargetInvalid("fault_targets_demo_only")
    normalised = validate_targets(entries)
    with transaction.atomic():
        FaultTarget.objects.filter(workspace=workspace).delete()
        FaultTarget.objects.bulk_create(FaultTarget(workspace=workspace, **entry) for entry in normalised)
    return len(normalised)


def target_for(service: str) -> FaultTarget | None:
    from ..workspaces.scope import demo_workspace

    return FaultTarget.objects.filter(workspace=demo_workspace(), service=service).first()


def target_list() -> list[dict]:
    from ..workspaces.scope import demo_workspace

    return [{"service": row.service, "fault_types": list(row.fault_types)}
            for row in FaultTarget.objects.filter(workspace=demo_workspace())]
