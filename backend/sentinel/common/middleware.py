"""Request middleware: browser hardening headers and a per-request correlation ID."""

import logging
import re
import uuid
from contextvars import ContextVar


class SecurityHeadersMiddleware:
    """Apply browser hardening headers to API responses served by Django."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'",
        )
        response.setdefault("Permissions-Policy", "camera=(), geolocation=(), microphone=()")
        response.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        response.setdefault("Cross-Origin-Resource-Policy", "same-origin")
        return response


REQUEST_ID_HEADER = "X-Request-ID"
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9-]{8,64}$")
_request_id: ContextVar[str | None] = ContextVar("sentinel_request_id", default=None)


def current_request_id() -> str | None:
    """The correlation ID of the request being served, or None outside a request."""

    return _request_id.get()


class RequestIdMiddleware:
    """Give every request a correlation ID: a safe incoming X-Request-ID or a new UUID.

    The ID is returned in the response header, stored on the request and read by log lines
    and audit entries through ``current_request_id``.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        incoming = request.META.get("HTTP_X_REQUEST_ID", "")
        request_id = incoming if _REQUEST_ID_PATTERN.match(incoming) else str(uuid.uuid4())
        request.request_id = request_id
        token = _request_id.set(request_id)
        try:
            response = self.get_response(request)
        finally:
            _request_id.reset(token)
        response[REQUEST_ID_HEADER] = request_id
        return response


class RequestIdLogFilter(logging.Filter):
    """Add ``request_id`` to every log record ("-" outside a request)."""

    def filter(self, record):
        record.request_id = current_request_id() or "-"
        return True
