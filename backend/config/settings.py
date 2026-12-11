import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

RAW_TELEMETRY_RETENTION_DAYS = max(1, int(os.environ.get("RAW_TELEMETRY_RETENTION_DAYS", "3")))

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "api", "testserver"]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "sentinel.apps.SentinelConfig",
]

MIDDLEWARE = [
    "sentinel.common.middleware.RequestIdMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "sentinel.common.middleware.SecurityHeadersMiddleware",
]

# Sentinel log lines carry the request's correlation ID; other loggers keep Django's defaults.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"request_id": {"()": "sentinel.common.middleware.RequestIdLogFilter"}},
    "formatters": {"plain": {"format": "%(levelname)s %(name)s %(message)s request_id=%(request_id)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "filters": ["request_id"], "formatter": "plain"}},
    "loggers": {"sentinel": {"handlers": ["console"], "level": os.environ.get("SENTINEL_LOG_LEVEL", "INFO"), "propagate": False}},
}

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ["POSTGRES_DB"],
        "USER": os.environ["POSTGRES_USER"],
        "PASSWORD": os.environ["POSTGRES_PASSWORD"],
        "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
    }
}

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
MODEL_ARTIFACT_DIR = Path(os.environ.get("MODEL_ARTIFACT_DIR", BASE_DIR / ".model-artifacts"))
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": REDIS_URL,
        "OPTIONS": {"CLIENT_CLASS": "django_redis.client.DefaultClient"},
    }
}

CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 30
CELERY_TASK_SOFT_TIME_LIMIT = 20
CELERY_BEAT_SCHEDULE = {
    "recover-recent-local-telemetry": {
        "task": "sentinel.tasks.recover_recent_local_telemetry",
        "schedule": 600.0,
    },
    "aggregate-completed-telemetry-minute": {
        "task": "sentinel.tasks.aggregate_completed_telemetry_minute",
        "schedule": 60.0,
    },
    "materialize-completed-telemetry-features": {
        "task": "sentinel.tasks.materialize_completed_telemetry_features",
        "schedule": 300.0,
    },
    "purge-expired-telemetry": {
        "task": "sentinel.tasks.purge_expired_telemetry",
        "schedule": 3600.0,
    },
    "purge-expired-audit-entries": {
        "task": "sentinel.tasks.purge_expired_audit_entries",
        "schedule": 86400.0,
    },
    "purge-expired-session-tokens": {
        "task": "sentinel.tasks.purge_expired_session_tokens",
        "schedule": 86400.0,
    },
    "purge-old-notifications": {
        "task": "sentinel.tasks.purge_old_notifications",
        "schedule": 86400.0,
    },
    "recover-expired-fault-experiments": {
        "task": "sentinel.tasks.recover_expired_fault_experiments",
        "schedule": 30.0,
    },
}

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "EXCEPTION_HANDLER": "sentinel.common.exceptions.demo_exception_handler",
    # JSON only: no endpoint accepts form posts or file uploads (customer data boundary).
    # OTLP views read their protobuf body directly.
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
}
AUTHENTICATION_BACKENDS = ["sentinel.auth.backends.UsernameOrEmailBackend"]
PASSWORD_HASHERS = ["django.contrib.auth.hashers.BCryptSHA256PasswordHasher"]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=10), "REFRESH_TOKEN_LIFETIME": timedelta(days=1),
    "ROTATE_REFRESH_TOKENS": True, "BLACKLIST_AFTER_ROTATION": True,
    "SIGNING_KEY": os.environ["JWT_SIGNING_KEY"], "ISSUER": "sentinelai-local", "AUDIENCE": "sentinelai-local",
}
# Docker Desktop exposes the local dashboard on either hostname.  Treat them
# identically so a user opening 127.0.0.1 does not fail CSRF origin checking.
CSRF_TRUSTED_ORIGINS = ["http://localhost:5174", "http://127.0.0.1:5174"]
# OTLP/HTTP ingestion from an OpenTelemetry Collector (spec otlp-ingestion). Empty or
# shorter than 32 characters keeps the endpoint disabled (503).
OTLP_INGEST_KEY = os.environ.get("SENTINEL_OTLP_INGEST_KEY", "")
# Signs fault-control requests to the demo system (spec demo-services-decoupling); the demo
# repository holds the same value. Empty or shorter than 32 characters disables experiments.
FAULT_CONTROL_SECRET = os.environ.get("SENTINEL_FAULT_CONTROL_SECRET", "")
# Fault targets must be on the local Docker network or this machine unless explicitly allowed.
FAULT_TARGET_ALLOW_REMOTE = os.environ.get("SENTINEL_FAULT_TARGET_ALLOW_REMOTE", "").lower() == "true"
# Incident notifications (spec incident-notifications). Webhook URLs are encrypted with
# NOTIFICATION_KEY (Fernet; comma-separated for rotation, newest first). Without it no
# channel can be added. NOTIFICATIONS_ENABLED=false stops all sending; the inbox still fills.
NOTIFICATION_KEY = os.environ.get("SENTINEL_NOTIFICATION_KEY", "")
NOTIFICATIONS_ENABLED = os.environ.get("SENTINEL_NOTIFICATIONS_ENABLED", "true").lower() != "false"
# Single sign-on (spec oidc-single-sign-on). Client secrets are encrypted with SSO_KEY (Fernet;
# comma-separated for rotation). Without it SSO can't be configured or used; local sign-in is
# unaffected. ALLOW_PRIVATE_ISSUER lets a local Keycloak be used for testing.
SSO_KEY = os.environ.get("SENTINEL_SSO_KEY", "")
SSO_ALLOW_PRIVATE_ISSUER = os.environ.get("SENTINEL_SSO_ALLOW_PRIVATE_ISSUER", "").lower() == "true"
# The dashboard address used in message links and as the SSO redirect origin.
PUBLIC_URL = os.environ.get("SENTINEL_PUBLIC_URL", "http://localhost:5174").rstrip("/")
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = False
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
