import io
import json
import tempfile
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError

from sentinel.management.commands.final_evaluation_report import detection_row, incident_row, wilson
from sentinel.models import FaultExperiment, Incident, IncidentMembership

from .test_analysis_accuracy import AccuracyFixtures

RCAEVAL = {
    "subset": "RE1-SS", "engine_version": "sentinel-root-cause-engine.v1",
    "summary": {"cases": 4, "unranked": 0, "methods": {
        "engine": {"ac@1": 0.75, "ac@1_ci": [0.25, 1.0], "ac@3": 1.0, "ac@3_ci": [1.0, 1.0], "ac@5": 1.0, "avg@5": 0.95},
        "random_expected": {"ac@1": 0.2, "ac@3": 0.6, "ac@5": 1.0},
    }},
}


class IntervalTests(AccuracyFixtures):
    def test_wilson_interval(self):
        self.assertIsNone(wilson(0, 0))
        low, high = wilson(8, 8)
        self.assertAlmostEqual(low, 0.676, places=3)
        self.assertEqual(high, 1.0)
        low, high = wilson(0, 40)
        self.assertEqual(low, 0.0)
        self.assertAlmostEqual(high, 0.0876, places=3)

    def test_rows(self):
        row = detection_row({"tp": 6, "fn": 2, "fp": 1, "normal": 20, "delays": [0, 300]})
        self.assertEqual((row["precision"], row["recall"], row["false_alert_rate"]), (6 / 7, 0.75, 0.05))
        self.assertEqual(row["median_delay_seconds"], 150)
        incidents = incident_row({"faults": 8, "incident": 7, "own": 6, "root": 5, "finding": 5, "finding_scored": 6,
                                  "false_incidents": 3, "hours": 12.0})
        self.assertEqual(incidents["own"]["count"], 6)
        self.assertEqual(incidents["finding"]["of"], 6)
        self.assertEqual(incidents["false_incidents_per_hour"], 0.25)


class ReportCommandTests(AccuracyFixtures):
    def setUp(self):
        super().setUp()
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.rcaeval = Path(self.folder.name) / "RE1-SS.json"
        self.rcaeval.write_text(json.dumps(RCAEVAL))

    def test_writes_tables_from_stored_results_without_changing_the_database(self):
        self.experiment("payments-api", "high_latency", 0)
        self.experiment("inventory-api", "database_slowdown", 60)
        self.experiment("notifications-api", "error_burst", 70)
        self.incident("payments-api", ("payments-api", 0))
        self.incident("inventory-api", ("inventory-api", 60), ("notifications-api", 70))
        self.incident("orders-api", ("orders-api", 120))  # a false alarm
        run = f"{(self.now - timedelta(minutes=5)).isoformat()},{(self.now + timedelta(hours=3)).isoformat()}"
        before = (Incident.objects.count(), IncidentMembership.objects.count(), FaultExperiment.objects.count())
        out = Path(self.folder.name) / "report"
        with patch("sentinel.incidents.analysis.call_external_llm") as provider:
            call_command("final_evaluation_report", "--protocol-commit", "abc1234", "--run", run,
                         "--rcaeval", str(self.rcaeval), "--out", str(out), stdout=io.StringIO())
        provider.assert_not_called()
        self.assertEqual((Incident.objects.count(), IncidentMembership.objects.count(), FaultExperiment.objects.count()), before)
        result = json.loads((out / "results.json").read_text())
        self.assertEqual(result["protocol_commit"], "abc1234")
        incidents = result["live"]["incidents"]
        self.assertEqual((incidents["faults"], incidents["incident"]["count"], incidents["own"]["count"]), (3, 3, 1))
        self.assertEqual(incidents["false_incidents"], 1)
        self.assertFalse(result["rcaeval"][0]["seen"])
        text = (out / "results.md").read_text()
        self.assertIn("protocol commit `abc1234`", text)
        self.assertIn("[the limits](limits.md)", text)
        self.assertIn("| Faults with their own incident | 1/3 (33.3%", text)
        self.assertIn("| Sentinel rule | 75.0 (25.0–100.0) | 100.0 (100.0–100.0) | 100.0 | 95.0 |", text)
        self.assertIn("| Random (expected) | 20.0 (–) |", text)

    def test_rejects_bad_input(self):
        out = str(Path(self.folder.name) / "report")
        with self.assertRaisesMessage(CommandError, "give at least one --run or --rcaeval"):
            call_command("final_evaluation_report", "--protocol-commit", "x", "--out", out)
        with self.assertRaisesMessage(CommandError, "run start must be before its end"):
            call_command("final_evaluation_report", "--protocol-commit", "x", "--out", out,
                         "--run", "2026-01-02T00:00:00Z,2026-01-01T00:00:00Z")
        with self.assertRaisesMessage(CommandError, "candidate model not found"):
            call_command("final_evaluation_report", "--protocol-commit", "x", "--out", out,
                         "--rcaeval", str(self.rcaeval), "--candidate", "if-missing")

    def test_seen_subset_is_marked_and_listed_last(self):
        seen = Path(self.folder.name) / "RE2-SS.json"
        seen.write_text(json.dumps({**RCAEVAL, "subset": "RE2-SS"}))
        out = Path(self.folder.name) / "report"
        call_command("final_evaluation_report", "--protocol-commit", "x", "--rcaeval", str(seen), "--rcaeval", str(self.rcaeval),
                     "--out", str(out), stdout=io.StringIO())
        result = json.loads((out / "results.json").read_text())
        self.assertEqual([(item["subset"], item["seen"]) for item in result["rcaeval"]], [("RE1-SS", False), ("RE2-SS", True)])
        self.assertIn("RE2-SS (4 cases) — partly seen", (out / "results.md").read_text())
