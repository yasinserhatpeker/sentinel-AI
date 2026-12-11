import logging
from datetime import timedelta

from celery import shared_task
from django.core.cache import cache
from django.utils import timezone

from .telemetry_pipeline import (
    aggregate_minute,
    backfill_feature_windows,
    completed_minute_start,
    feature_window_start,
    materialize_feature_window,
    purge_expired_events,
)

logger = logging.getLogger(__name__)


def _for_each_workspace(work) -> int:
    """Run ``work`` once inside every workspace's scope, so no task mixes tenants.

    A failure in one workspace is logged and does not stop the others.
    """

    from .models import Workspace
    from .workspaces.scope import demo_workspace, use_workspace

    demo_workspace()
    total = 0
    failures = 0
    for workspace in Workspace.objects.order_by("created_at", "slug"):
        with use_workspace(workspace):
            try:
                total += work() or 0
            except Exception:
                failures += 1
                logger.exception("workspace task failed", extra={"workspace": workspace.slug})
    if failures:
        raise RuntimeError("workspace_task_failed")
    return total


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def aggregate_completed_telemetry_minute(self, window_start: str | None = None) -> int:
    """Aggregate a completed UTC minute; update-or-create makes retried windows safe."""

    if window_start:
        from datetime import datetime

        requested_window = datetime.fromisoformat(window_start.replace("Z", "+00:00"))
    else:
        requested_window = completed_minute_start()
    return _for_each_workspace(lambda: aggregate_minute(requested_window))


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def purge_expired_telemetry(self) -> int:
    """Delete raw telemetry older than the configured local retention period."""

    return _for_each_workspace(purge_expired_events)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def purge_expired_audit_entries(self) -> int:
    """Delete audit entries older than each project's retention (account events: one year)."""

    from .audit import purge_expired_entries

    return purge_expired_entries()


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def purge_expired_session_tokens(self) -> int:
    """Delete expired refresh-token records; their text is never stored."""

    from django.utils import timezone

    from .auth.token_storage import purge_expired_tokens

    return purge_expired_tokens(timezone.now())


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def materialize_completed_telemetry_features(self, window_start: str | None = None) -> int:
    """Write and score retry-safe five-minute feature vectors."""

    if window_start:
        from datetime import datetime

        requested_window = datetime.fromisoformat(window_start.replace("Z", "+00:00"))
    else:
        # Beat may run a few minutes into the current five-minute bucket. Use
        # the previous bucket so all five source minutes are complete instead
        # of repeatedly selecting an in-progress window that cannot materialize.
        requested_window = feature_window_start(completed_minute_start()) - timedelta(minutes=5)
    from .detection.service import score_feature_window
    from .detection.evaluation import evaluate_experiments_for_window
    from .incidents.correlation import correlate_window, resolve_quiet_incidents

    completed_window = feature_window_start(requested_window)

    def materialize_and_score() -> int:
        materialized = materialize_feature_window(requested_window)
        score_feature_window(completed_window)
        evaluate_experiments_for_window(completed_window)
        correlate_window(completed_window)
        resolve_quiet_incidents()
        return materialized

    return _for_each_workspace(materialize_and_score)


@shared_task(bind=True, autoretry_for=(), max_retries=3)
def analyze_incident_root_cause(self, analysis_id: str) -> None:
    """Run advisory provider calls away from the HTTP and detection paths.

    Each run makes one provider request. A busy provider re-queues the task on the
    approved schedule instead of sleeping inside the worker.
    """

    from .incidents.analysis import TransientProviderError, analysis_retry_countdown, complete_analysis
    from .models import IncidentAnalysis, Workspace
    from .workspaces.scope import demo_workspace, use_workspace

    # The analysis belongs to its incident's workspace; every read it makes stays there.
    workspace_id = IncidentAnalysis.objects.filter(pk=analysis_id).values_list("incident__workspace_id", flat=True).first()
    workspace = Workspace.objects.filter(pk=workspace_id).first() if workspace_id else demo_workspace()
    try:
        with use_workspace(workspace):
            complete_analysis(analysis_id, final_attempt=self.request.retries >= self.max_retries)
    except TransientProviderError as error:
        countdown = analysis_retry_countdown(self.request.retries, error.retry_after)
        logger.info("incident analysis retry scheduled", extra={
            "analysis_id": str(analysis_id), "attempt": self.request.retries + 1,
            "failure_code": str(error), "countdown_seconds": countdown,
        })
        raise self.retry(exc=error, countdown=countdown)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def backfill_telemetry_features(self, start: str, end: str) -> int:
    """Bounded internal backfill for local model-training features."""

    from datetime import datetime

    return backfill_feature_windows(
        datetime.fromisoformat(start.replace("Z", "+00:00")),
        datetime.fromisoformat(end.replace("Z", "+00:00")),
    )


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=2)
def recover_recent_local_telemetry(self) -> dict:
    """Replay only retained, completed local observations after missed beat ticks."""

    lease_key = "telemetry:recovery:local"
    if not cache.add(lease_key, "1", timeout=600):
        return {"status": "already_running"}
    try:
        from .telemetry_pipeline.recovery import repair_report

        end = completed_minute_start(timezone.now())
        start = end - timedelta(hours=24)
        report = repair_report(start=start, end=end, apply=True)
        return {
            "status": "complete",
            "incomplete_aggregate_minutes": report["incomplete_aggregate_minutes"],
            "feature_rows_updated": report["feature_rows_updated"],
        }
    finally:
        cache.delete(lease_key)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def recover_expired_fault_experiments(self) -> int:
    """Watchdog that clears expired local faults and closes recovery windows."""

    from .faults.orchestration import recover_expired_experiments

    return recover_expired_experiments()


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def fan_out_incident_event(self, incident_id: str, event: str, severity: str) -> int:
    """Inbox entries and Slack/Teams deliveries for one incident change (safe to repeat)."""

    from .notifications.dispatch import fan_out

    deliveries = fan_out(incident_id, event, severity)
    for delivery_id in deliveries:
        deliver_notification.delay(delivery_id)
    return len(deliveries)


@shared_task(bind=True, max_retries=None)
def deliver_notification(self, delivery_id: str, attempt: int = 0) -> None:
    """Send one message; retries are scheduled by the dispatcher's backoff, not Celery's."""

    from .notifications.dispatch import deliver

    delay = deliver(delivery_id, attempt)
    if delay is not None:
        deliver_notification.apply_async((delivery_id, attempt + 1), countdown=delay)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def purge_old_notifications(self) -> int:
    """Delivery and inbox rows live 90 days."""

    from .notifications.dispatch import purge_old

    deliveries, inbox = purge_old()
    return deliveries + inbox
