import io
import json
import tempfile
import zipfile
from pathlib import Path

from django.core.management import call_command
from django.test import SimpleTestCase

from sentinel.detection.benchmarks.rcaeval_engine import (
    accuracy_at, avg_at_5, bootstrap_interval, random_accuracy_at, rankings, score_archive, summarize,
)
from sentinel.incidents.root_cause_engine import choose_root, rank_services

from .test_rcaeval_llm import archive


class EngineRankingTests(SimpleTestCase):
    def test_ranking_puts_the_root_first_and_is_deterministic(self):
        onset = {"orders": 0, "carts": 0, "user": 5}
        deviations = {"orders": [{"change": 2.0, "score": 9.0}], "carts": [{"change": 8.0, "score": 4.0}], "user": [{"change": 50.0}]}
        ranking = rank_services(onset, deviations)
        self.assertEqual(ranking, ["carts", "orders", "user"])
        self.assertEqual(choose_root(onset, deviations), ranking[0])
        self.assertEqual(rank_services(dict(reversed(list(onset.items()))), deviations), ranking)
        self.assertEqual(rank_services({}, {}), [])

    def test_ablations_rank_by_one_part_of_the_rule(self):
        context = {
            "onset_minutes": {"a": 0, "b": 2},
            "decisions": [
                {"service": "a", "deviations": [{"change": 2.0, "score": 3.0}]},
                {"service": "b", "deviations": [{"change": 9.0, "score": 1.0}]},
            ],
        }
        ranked = rankings(context)
        self.assertEqual(ranked["engine"], ["a", "b"])
        self.assertEqual(ranked["earliest_only"], ["a", "b"])
        self.assertEqual(ranked["largest_change_only"], ["b", "a"])
        self.assertEqual(ranked["robust_score_only"], ["a", "b"])
        self.assertEqual(rankings(None)["engine"], [])

    def test_metrics_and_intervals(self):
        ranks = [1, 2, None, 1]
        self.assertEqual(accuracy_at(ranks, 1), 0.5)
        self.assertEqual(accuracy_at(ranks, 3), 0.75)
        self.assertAlmostEqual(avg_at_5(ranks), (0.5 + 0.75 * 4) / 5)
        low, high = bootstrap_interval(ranks, lambda sample: accuracy_at(sample, 1))
        self.assertLessEqual(low, 0.5)
        self.assertGreaterEqual(high, 0.5)
        self.assertEqual(bootstrap_interval(ranks, lambda sample: accuracy_at(sample, 1)), (low, high), "fixed seed")
        self.assertEqual(random_accuracy_at([{"services": 4}, {"services": 2}], 1), (0.25 + 0.5) / 2)


class EngineArchiveTests(SimpleTestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = archive(Path(self.folder.name) / "RE2-SS.zip", roots=(("carts", "cpu"), ("orders", "cpu")), repeats=(1, 2))

    def test_every_case_is_scored_without_sampling(self):
        with zipfile.ZipFile(self.path) as source:
            cases = score_archive(source, "RE2-SS")
        self.assertEqual(len(cases), 4)
        self.assertEqual({case["ranks"]["engine"] for case in cases}, {1})
        summary = summarize(cases)
        self.assertEqual(summary["methods"]["engine"]["ac@1"], 1.0)
        self.assertEqual(summary["methods"]["random_expected"]["ac@1"], 0.5)
        self.assertEqual(summary["engine_ac@1_by_fault"], {"cpu": {"cases": 4, "ac@1": 1.0}})

    def test_command_prints_the_table_and_writes_json(self):
        out = Path(self.folder.name) / "result.json"
        output = io.StringIO()
        call_command("benchmark_rcaeval_engine", str(self.path), "--subset", "RE2-SS", "--json", str(out), "--lang", "en", stdout=output)
        text = output.getvalue()
        self.assertIn("Sentinel rule", text)
        self.assertIn("Random (expected)", text)
        self.assertIn("Cases: 4, root never ranked: 0", text)
        saved = json.loads(out.read_text())
        self.assertEqual(saved["summary"]["cases"], 4)
        self.assertEqual(len(saved["cases"]), 4)
