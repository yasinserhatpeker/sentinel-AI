"""Disposable SQLite settings for fast local unit verification."""

from .settings import *  # noqa: F403,F401

import sys
from types import ModuleType

telemetry_stub = ModuleType("sentinel.common.instrumentation")
for name in ("configure_telemetry", "record_report_task_enqueued", "record_report_task_dequeued", "record_report_task_failed"):
    setattr(telemetry_stub, name, lambda *args, **kwargs: None)
sys.modules["sentinel.common.instrumentation"] = telemetry_stub

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
MIGRATION_MODULES = {"sentinel": None}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
LOGGING["loggers"]["sentinel"]["level"] = "CRITICAL"  # noqa: F405 - keep test output quiet
