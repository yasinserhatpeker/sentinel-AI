from django.apps import AppConfig


class SentinelConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "sentinel"

    def ready(self) -> None:
        from .auth import token_storage  # noqa: F401  (connects the signal)
        from .common.instrumentation import configure_telemetry

        configure_telemetry()

