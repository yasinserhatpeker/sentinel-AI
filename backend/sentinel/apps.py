from django.apps import AppConfig


class SentinelConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "sentinel"

    def ready(self) -> None:
        from .common.instrumentation import configure_telemetry

        configure_telemetry()

