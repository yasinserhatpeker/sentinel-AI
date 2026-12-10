from datetime import timedelta

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase
from django.utils import timezone

from sentinel.management.commands.run_full_fault_holdout import gap_start
from sentinel.models import FaultExperiment


class HoldoutGapTests(SimpleTestCase):
    def test_gap_counts_from_the_end_of_recovery(self):
        stopped = timezone.now()
        previous = FaultExperiment(stopped_at=stopped, recovery_until=stopped + timedelta(minutes=5))
        self.assertEqual(gap_start(previous, timedelta(minutes=30)), stopped + timedelta(minutes=35))
        self.assertEqual(gap_start(FaultExperiment(stopped_at=stopped), timedelta(minutes=30)), stopped + timedelta(minutes=30))

    def test_no_gap_for_the_first_fault_or_the_default(self):
        self.assertIsNone(gap_start(None, timedelta(minutes=30)))
        self.assertIsNone(gap_start(FaultExperiment(stopped_at=timezone.now()), timedelta(0)))

    def test_gap_outside_the_allowed_range_is_rejected_before_any_fault(self):
        for value in ("5", "14", "61", "-1"):
            with self.subTest(value=value), self.assertRaisesMessage(CommandError, "gap-minutes must be 0 or between 15 and 60"):
                call_command("run_full_fault_holdout", "--gap-minutes", value)
