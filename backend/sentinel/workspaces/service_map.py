"""A project's declared service map (spec demo-services-decoupling).

The map says which services a project has and which services each one calls. Model
features take their dependency context from it, so no monitored system is named in code.
"""

from __future__ import annotations

import re

from django.db import transaction

from ..models import SERVICE_MAP_LIMITS, ServiceMapEntry

SERVICE_NAME = re.compile(r"^[a-z][a-z0-9_.-]{0,95}$")


class ServiceMapInvalid(ValueError):
    """The submitted map breaks a rule; the message is a stable error code."""


def validate_entries(entries) -> list[dict]:
    """Normalise ``[{service, description?, depends_on?}]`` or raise ``ServiceMapInvalid``."""

    if not isinstance(entries, list):
        raise ServiceMapInvalid("service_map_invalid")
    if len(entries) > SERVICE_MAP_LIMITS["services"]:
        raise ServiceMapInvalid("service_map_too_many_services")
    normalised, seen, edges = [], set(), 0
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) - {"service", "description", "depends_on"}:
            raise ServiceMapInvalid("service_map_invalid")
        service = entry.get("service")
        description = entry.get("description", "") or ""
        depends_on = entry.get("depends_on", []) or []
        if not isinstance(service, str) or not SERVICE_NAME.fullmatch(service):
            raise ServiceMapInvalid("service_map_service_invalid")
        if service in seen:
            raise ServiceMapInvalid("service_map_service_duplicate")
        if not isinstance(description, str) or len(description) > 160:
            raise ServiceMapInvalid("service_map_description_invalid")
        if not isinstance(depends_on, list) or any(not isinstance(name, str) or not SERVICE_NAME.fullmatch(name) for name in depends_on):
            raise ServiceMapInvalid("service_map_dependency_invalid")
        if service in depends_on:
            raise ServiceMapInvalid("service_map_self_dependency")
        if len(set(depends_on)) != len(depends_on):
            raise ServiceMapInvalid("service_map_dependency_duplicate")
        seen.add(service)
        edges += len(depends_on)
        normalised.append({"service": service, "description": description.strip(), "depends_on": list(depends_on)})
    if edges > SERVICE_MAP_LIMITS["edges"]:
        raise ServiceMapInvalid("service_map_too_many_edges")
    unknown = {name for entry in normalised for name in entry["depends_on"]} - seen
    if unknown:
        raise ServiceMapInvalid("service_map_dependency_unknown")
    return normalised


def replace_service_map(workspace, entries) -> dict[str, int]:
    """Replace the project's map atomically; returns the counts."""

    normalised = validate_entries(entries)
    with transaction.atomic():
        ServiceMapEntry.objects.filter(workspace=workspace).delete()
        ServiceMapEntry.objects.bulk_create(ServiceMapEntry(workspace=workspace, **entry) for entry in normalised)
    return {"services": len(normalised), "edges": sum(len(entry["depends_on"]) for entry in normalised)}


def map_entries(workspace) -> list[dict]:
    return [
        {"service": row.service, "description": row.description, "depends_on": list(row.depends_on)}
        for row in ServiceMapEntry.objects.filter(workspace=workspace)
    ]


def service_dependencies(workspace=None) -> tuple[tuple[str, str], ...]:
    """``(caller, called)`` pairs of a project, by default the active (or demo) one."""

    if workspace is None:
        from .scope import active_workspace, demo_workspace

        workspace = active_workspace() or demo_workspace()
    rows = ServiceMapEntry.objects.filter(workspace=workspace).values_list("service", "depends_on")
    return tuple((service, called) for service, depends_on in rows for called in depends_on)


def dependency_graph(workspace=None) -> dict[str, frozenset[str]]:
    """Each service's directly called services, from the project's map."""

    graph: dict[str, set[str]] = {}
    for caller, called in service_dependencies(workspace):
        graph.setdefault(caller, set()).add(called)
    return {service: frozenset(called) for service, called in graph.items()}
