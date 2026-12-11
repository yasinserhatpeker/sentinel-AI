"""OTLP/HTTP (protobuf) to the existing telemetry.v1 and technical-evidence contracts.

Only allowlisted resource attributes, span fields and metrics leave this module. The raw
OTLP body is decoded in memory and never stored or logged.
"""

from __future__ import annotations

import re
import uuid
import zlib
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from django.utils import timezone

from ..workspaces.scope import DEMO_WORKSPACE_SLUG, active_workspace
from google.protobuf.message import DecodeError
from opentelemetry.proto.collector.metrics.v1.metrics_service_pb2 import (
    ExportMetricsServiceRequest,
    ExportMetricsServiceResponse,
)
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
    ExportTraceServiceRequest,
    ExportTraceServiceResponse,
)
from opentelemetry.proto.trace.v1.trace_pb2 import Span, Status

OTLP_CONTENT_TYPE = "application/x-protobuf"
MAX_BODY_BYTES = 1024 * 1024
MAX_ITEMS = 2000
MAX_ROUTES_PER_SERVICE = 200
ALLOWED_ENVIRONMENTS = ("local",)
WORKSPACE_ENVIRONMENT_PATTERN = re.compile(r"^[a-z][a-z0-9-]{0,31}$")
EVENT_NAMESPACE = uuid.UUID("6f1c3c1e-6c0b-5d8e-9a52-2d1f3d0b7a10")

SERVICE_PATTERN = re.compile(r"^[a-z][a-z0-9_.-]{0,95}$")
TOKEN_PATTERN = re.compile(r"^[a-zA-Z0-9_.-]{1,96}$")
HTTP_METHODS = frozenset(("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "TRACE", "CONNECT"))
# Allowlisted container metrics from the Collector's docker_stats receiver.
CONTAINER_METRICS = {
    "container.cpu.utilization": ("runtime.cpu.usage", "percent", 1.0),
    "container.memory.usage.total": ("runtime.memory.usage", "mb", 1 / (1024 * 1024)),
}


class OtlpRequestError(Exception):
    """The whole request is rejected; nothing is written."""

    def __init__(self, status: int, code: str) -> None:
        super().__init__(code)
        self.status = status
        self.code = code


@dataclass
class Conversion:
    metric_events: list[dict] = field(default_factory=list)
    evidence: list[dict] = field(default_factory=list)
    rejected: int = 0
    reasons: set[str] = field(default_factory=set)

    def reject(self, reason: str, count: int = 1) -> None:
        self.rejected += count
        self.reasons.add(reason)

    @property
    def message(self) -> str:
        # Bounded and free of payload values: only fixed reason codes.
        return ",".join(sorted(self.reasons))[:200]


def read_body(raw: bytes, content_type: str, content_encoding: str) -> bytes:
    """Check content type, size and gzip; decompressed size is capped as well."""

    if content_type.split(";", 1)[0].strip().lower() != OTLP_CONTENT_TYPE:
        raise OtlpRequestError(415, "otlp_content_type_unsupported")
    if len(raw) > MAX_BODY_BYTES:
        raise OtlpRequestError(413, "otlp_body_too_large")
    encoding = content_encoding.strip().lower()
    if encoding in ("", "identity"):
        return raw
    if encoding != "gzip":
        raise OtlpRequestError(415, "otlp_content_encoding_unsupported")
    try:
        decompressor = zlib.decompressobj(16 + zlib.MAX_WBITS)
        body = decompressor.decompress(raw, MAX_BODY_BYTES + 1)
    except zlib.error as error:
        raise OtlpRequestError(400, "otlp_gzip_invalid") from error
    if len(body) > MAX_BODY_BYTES or decompressor.unconsumed_tail:
        raise OtlpRequestError(413, "otlp_body_too_large")
    return body


def _parse(message_type, body: bytes):
    message = message_type()
    try:
        message.ParseFromString(body)
    except DecodeError as error:
        raise OtlpRequestError(400, "otlp_protobuf_invalid") from error
    return message


def _attribute(attributes, *keys: str):
    values = {item.key: item.value for item in attributes if item.key in keys}
    for key in keys:
        value = values.get(key)
        if value is None:
            continue
        kind = value.WhichOneof("value")
        if kind in ("string_value", "int_value", "double_value", "bool_value"):
            return getattr(value, kind)
    return None


def _token(value, fallback: str = "") -> str:
    text = str(value) if value is not None else ""
    return text if TOKEN_PATTERN.fullmatch(text) else fallback


@dataclass(frozen=True)
class ResourceContext:
    environment: str
    service: str
    instance: str
    deployment_id: str


def resource_context(resource, conversion: Conversion, count: int) -> ResourceContext | None:
    """Context from resource attributes only; an invalid resource drops all its items."""

    attributes = resource.attributes
    service = _attribute(attributes, "service.name")
    if not isinstance(service, str) or not SERVICE_PATTERN.fullmatch(service):
        conversion.reject("service_invalid", count)
        return None
    environment = _attribute(attributes, "deployment.environment.name", "deployment.environment")
    if not _environment_allowed(environment):
        conversion.reject("environment_not_allowed", count)
        return None
    instance = _token(_attribute(attributes, "service.instance.id", "container.name", "host.name"), "otlp")
    deployment = _token(_attribute(attributes, "service.version"))
    return ResourceContext(environment, service, instance[:96], deployment)


def _tenant_workspace():
    """The ingesting workspace when it is not the demo stack; demo IDs stay unchanged."""

    workspace = active_workspace()
    return workspace if workspace is not None and workspace.slug != DEMO_WORKSPACE_SLUG else None


def _environment_allowed(environment) -> bool:
    if _tenant_workspace() is None:
        return environment in ALLOWED_ENVIRONMENTS
    return isinstance(environment, str) and WORKSPACE_ENVIRONMENT_PATTERN.fullmatch(environment) is not None


def _event_id(*parts: str) -> uuid.UUID:
    # Event IDs are primary keys: another workspace's identical span or data point
    # must never collide with (and silently replace) this workspace's event.
    tenant = _tenant_workspace()
    if tenant is not None:
        parts = (str(tenant.pk), *parts)
    return uuid.uuid5(EVENT_NAMESPACE, ":".join(parts))


def _timestamp(unix_nano: int) -> datetime:
    return datetime.fromtimestamp(unix_nano / 1e9, tz=UTC)


def _in_window(observed_at: datetime) -> bool:
    # Same window as the telemetry.v1 serializer.
    now = timezone.now()
    return now - timedelta(days=7) <= observed_at <= now + timedelta(minutes=5)


def _route(value) -> str:
    # Same shaping as the direct sender: a bounded label, never raw path or query values.
    text = re.sub(r"[^a-zA-Z0-9_.-]", ".", str(value or "").strip("/"))[:64].strip(".")
    return text or "root"


def allowed_dimensions(dimensions: dict) -> dict:
    """Keep only allow-listed labels with an allowed shape; the same rules as the direct API."""

    from ..serializers.ingestion import DIMENSION_RULES

    return {key: value for key, value in dimensions.items()
            if key in DIMENSION_RULES and isinstance(value, str) and DIMENSION_RULES[key].fullmatch(value)}


def _metric_event(context: ResourceContext, event_id: uuid.UUID, observed_at: datetime, name: str,
                  value: float, unit: str, trace_id: str = "", dimensions: dict | None = None) -> dict:
    event_context = {"environment": context.environment, "service": context.service, "instance": context.instance}
    if context.deployment_id:
        event_context["deployment_id"] = context.deployment_id
    if trace_id:
        event_context["trace_id"] = trace_id
    return {
        "event_id": event_id, "observed_at": observed_at,
        "metric": {"name": name, "value": float(value), "unit": unit},
        "context": event_context, "dimensions": allowed_dimensions(dimensions or {}),
    }


def convert_traces(body: bytes) -> Conversion:
    request = _parse(ExportTraceServiceRequest, body)
    total = sum(len(scope.spans) for resource in request.resource_spans for scope in resource.scope_spans)
    if total > MAX_ITEMS:
        raise OtlpRequestError(413, "otlp_too_many_spans")
    conversion = Conversion()
    routes: dict[str, set[str]] = {}
    for resource_spans in request.resource_spans:
        count = sum(len(scope.spans) for scope in resource_spans.scope_spans)
        context = resource_context(resource_spans.resource, conversion, count)
        if context is None:
            continue
        for scope_spans in resource_spans.scope_spans:
            for span in scope_spans.spans:
                _convert_span(span, context, conversion, routes.setdefault(context.service, set()))
    return conversion


def _convert_span(span, context: ResourceContext, conversion: Conversion, routes: set[str]) -> None:
    if len(span.trace_id) != 16 or len(span.span_id) != 8 or span.end_time_unix_nano < span.start_time_unix_nano:
        conversion.reject("span_invalid")
        return
    observed_at = _timestamp(span.end_time_unix_nano)
    if not _in_window(observed_at):
        conversion.reject("timestamp_out_of_range")
        return
    trace_id = span.trace_id.hex()
    span_key = f"{trace_id}:{span.span_id.hex()}"
    duration_ms = min((span.end_time_unix_nano - span.start_time_unix_nano) / 1e6, 600000.0)

    if span.kind == Span.SPAN_KIND_SERVER:
        status_code = _attribute(span.attributes, "http.response.status_code", "http.status_code")
        status_code = int(status_code) if isinstance(status_code, (int, float)) else 0
        failed = status_code >= 500 or span.status.code == Status.STATUS_CODE_ERROR
        route = _route(_attribute(span.attributes, "http.route"))
        if route not in routes and len(routes) >= MAX_ROUTES_PER_SERVICE:
            route = "other"
        routes.add(route)
        dimensions = {"route": route}
        if 100 <= status_code <= 599:
            dimensions["status_class"] = f"{status_code // 100}xx"
        method = _attribute(span.attributes, "http.request.method", "http.method")
        if isinstance(method, str) and method:
            # OpenTelemetry's convention: a non-standard method is reported as _OTHER.
            dimensions["method"] = method if method in HTTP_METHODS else "_OTHER"
        for name, value, unit in (
            ("http.server.request_count", 1.0, "requests"),
            ("http.server.error_rate", 1.0 if failed else 0.0, "ratio"),
            ("http.server.duration", duration_ms, "ms"),
        ):
            conversion.metric_events.append(_metric_event(
                context, _event_id(span_key, name), observed_at, name, value, unit, trace_id, dimensions,
            ))
        conversion.evidence.append({
            "event_id": _event_id(span_key, "evidence"), "observed_at": observed_at,
            "kind": "span", "environment": context.environment, "service": context.service,
            "deployment_id": context.deployment_id, "trace_id": trace_id, "correlation_id": None,
            "event_code": "http.server", "severity": "error" if failed else "info", "duration_ms": duration_ms,
        })
        return

    if span.kind == Span.SPAN_KIND_CLIENT and _attribute(span.attributes, "db.system.name", "db.system"):
        for name, value, unit in (("db.query.duration", duration_ms, "ms"), ("db.connection.usage", 1.0, "connections")):
            conversion.metric_events.append(_metric_event(
                context, _event_id(span_key, name), observed_at, name, value, unit, trace_id,
            ))
        return
    # Internal, producer/consumer and non-database client spans carry nothing the detector reads.


def convert_metrics(body: bytes) -> Conversion:
    request = _parse(ExportMetricsServiceRequest, body)
    total = 0
    for resource_metrics in request.resource_metrics:
        for scope_metrics in resource_metrics.scope_metrics:
            for metric in scope_metrics.metrics:
                total += _data_point_count(metric)
    if total > MAX_ITEMS:
        raise OtlpRequestError(413, "otlp_too_many_data_points")
    conversion = Conversion()
    for resource_metrics in request.resource_metrics:
        count = sum(_data_point_count(metric) for scope in resource_metrics.scope_metrics for metric in scope.metrics)
        context = resource_context(resource_metrics.resource, conversion, count)
        if context is None:
            continue
        for scope_metrics in resource_metrics.scope_metrics:
            for metric in scope_metrics.metrics:
                _convert_metric(metric, context, conversion)
    return conversion


def _data_points(metric):
    kind = metric.WhichOneof("data")
    if kind in ("gauge", "sum"):
        return getattr(metric, kind).data_points, True
    if kind is None:
        return (), True
    return getattr(metric, kind).data_points, False


def _data_point_count(metric) -> int:
    points, _ = _data_points(metric)
    return len(points)


def _convert_metric(metric, context: ResourceContext, conversion: Conversion) -> None:
    points, numeric = _data_points(metric)
    mapping = CONTAINER_METRICS.get(metric.name)
    if mapping is None or not numeric:
        if points:
            conversion.reject("metric_not_allowed", len(points))
        return
    name, unit, scale = mapping
    for point in points:
        kind = point.WhichOneof("value")
        if kind not in ("as_double", "as_int"):
            conversion.reject("data_point_invalid")
            continue
        observed_at = _timestamp(point.time_unix_nano)
        if not _in_window(observed_at):
            conversion.reject("timestamp_out_of_range")
            continue
        value = float(getattr(point, kind)) * scale
        conversion.metric_events.append(_metric_event(
            context, _event_id(context.service, context.instance, metric.name, str(point.time_unix_nano)),
            observed_at, name, value, unit,
        ))


def trace_response(conversion: Conversion) -> bytes:
    response = ExportTraceServiceResponse()
    if conversion.rejected:
        response.partial_success.rejected_spans = conversion.rejected
        response.partial_success.error_message = conversion.message
    return response.SerializeToString()


def metrics_response(conversion: Conversion) -> bytes:
    response = ExportMetricsServiceResponse()
    if conversion.rejected:
        response.partial_success.rejected_data_points = conversion.rejected
        response.partial_success.error_message = conversion.message
    return response.SerializeToString()
