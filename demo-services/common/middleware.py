from __future__ import annotations

import time
import uuid
import os
import resource
import re
import hashlib
import random

from django.db import connection
from django.http import JsonResponse

from .fault import active_fault, clear_fault_on_startup, ensure_cpu_burner
from .telemetry import publish_deployment, publish_measurements, publish_request_evidence, request_measurements


def current_memory_mb() -> float:
    """Read current RSS on Linux so memory recovery is observable."""

    try:
        with open("/proc/self/statm", encoding="ascii") as statm:
            resident_pages = int(statm.read().split()[1])
        return resident_pages * os.sysconf("SC_PAGE_SIZE") / 1024 / 1024
    except (OSError, ValueError, IndexError):
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


class TelemetryMiddleware:
    """Measures real Django request and recorded ORM query timings."""

    def __init__(self, get_response):
        self.get_response = get_response
        self._memory_pressure_buffer = None
        clear_fault_on_startup()
        # Django builds the middleware once per server process, so this is one release per start.
        publish_deployment(os.environ.get("SENTINEL_SERVICE_NAME", ""))

    def __call__(self, request):
        # Compose probes keep containers observable but must not distort the
        # business-traffic telemetry displayed in SentinelAI.
        if request.path in ("/health/", "/_internal/fault-control/"):
            return self.get_response(request)
        started = time.perf_counter()
        cpu_started = time.process_time()
        query_start = len(connection.queries)
        fault = active_fault()
        if fault and fault["scenario"] == "memory-pressure":
            size = int(fault["parameters"]["memory_mb"]) * 1024 * 1024
            if self._memory_pressure_buffer is None or len(self._memory_pressure_buffer) != size:
                self._memory_pressure_buffer = bytearray(size)
                for offset in range(0, size, 4096):
                    self._memory_pressure_buffer[offset] = 1
        else:
            self._memory_pressure_buffer = None
        if fault and fault["scenario"] == "latency":
            time.sleep(float(fault["parameters"]["delay_ms"]) / 1000)
        if fault and fault["scenario"] == "cpu-spike":
            ensure_cpu_burner(fault)
            until = time.process_time() + float(fault["parameters"]["burn_ms"]) / 1000
            while time.process_time() < until:
                pass
        try:
            should_error = False
            if fault and fault["scenario"] == "errors" and request.path != "/health/":
                bucket = int(time.time())
                digest = hashlib.sha256(f"{fault['seed']}:{request.path}:{bucket}".encode()).hexdigest()
                should_error = random.Random(int(digest[:16], 16)).random() < float(fault["parameters"]["error_probability"])
            if should_error:
                response = JsonResponse({"error": "injected_failure"}, status=503)
            elif fault and fault["scenario"] == "database-load":
                with connection.cursor() as cursor:
                    for _ in range(int(fault["parameters"]["query_count"])):
                        cursor.execute("SELECT pg_sleep(0.002)")
                response = self.get_response(request)
            elif fault and fault["scenario"] == "database-slowdown":
                delay = float(fault["parameters"]["delay_ms"]) / 1000

                # The database itself waits, so any language's database
                # instrumentation measures the slowdown. The raw driver cursor
                # bypasses Django's wrappers and cannot recurse into this one.
                def delayed_execute(execute, sql, params, many, context):
                    context["cursor"].cursor.execute("SELECT pg_sleep(%s)", [delay])
                    return execute(sql, params, many, context)

                with connection.execute_wrapper(delayed_execute):
                    response = self.get_response(request)
            else:
                response = self.get_response(request)
        except Exception:
            self._publish(request, 500, started, cpu_started, query_start)
            raise
        self._publish(request, response.status_code, started, cpu_started, query_start)
        return response

    def _publish(self, request, status_code, started, cpu_started, query_start):
        queries = connection.queries[query_start:]
        query_duration_ms = sum(float(query.get("time", 0)) for query in queries) * 1000
        service = os.environ.get("SENTINEL_SERVICE_NAME", "")
        # Services monitored through OpenTelemetry auto-instrumentation do not use this sender.
        if os.environ.get("SENTINEL_DIRECT_TELEMETRY", "true").lower() == "false":
            return
        if service:
            duration_ms = (time.perf_counter() - started) * 1000
            cpu_percent = min(100.0, ((time.process_time() - cpu_started) * 1000 / max(duration_ms, 1)) * 100)
            memory_mb = current_memory_mb()
            # The ingestion schema intentionally rejects raw URL values. Keep a
            # bounded, route-like technical label that cannot contain query or
            # identifier data (for example, /v1/orders/ -> v1.orders).
            route = re.sub(r"[^a-zA-Z0-9_.-]", ".", request.path.strip("/"))[:64].strip(".") or "root"
            correlation_id = request.headers.get("X-Correlation-ID", "")
            dimensions = {"route": route, "status_class": f"{status_code // 100}xx"}
            if re.fullmatch(r"[a-f0-9-]{36}", correlation_id):
                dimensions["correlation_id"] = correlation_id
            incoming_trace_id = request.headers.get("X-Trace-ID", "")
            trace_id = incoming_trace_id.lower() if re.fullmatch(r"[a-fA-F0-9]{32}", incoming_trace_id) else uuid.uuid4().hex
            publish_measurements(service, trace_id, request_measurements(status_code, duration_ms, query_duration_ms, len(queries), cpu_percent, memory_mb), dimensions)
            publish_request_evidence(service, trace_id, duration_ms, status_code, correlation_id if "correlation_id" in dimensions else "")
