import csv
import io
import json
import tempfile
from pathlib import Path
from unittest import mock

from django.core.management import call_command
from django.test import SimpleTestCase

from sentinel.detection.benchmarks import petshop as petshop_benchmark
from sentinel.detection.benchmarks.petshop import (
    benchmark_petshop, build_features, describe_petshop_structure, map_columns, read_metrics,
)

NODES = ("PetSite", "petInfo_AWS::DynamoDB::Table")
COLUMNS = [
    ("latency", "Average"), ("latency", "p50"), ("latency", "p95"),
    ("requests", "Sum"), ("availability", "Average"),
]
START = 1_692_608_400


def write_metrics(path: Path, timestamps, *, faulty_from=None, faulty_node=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    output = io.StringIO()
    writer = csv.writer(output)
    header = [(node, metric, statistic) for metric, statistic in COLUMNS for node in NODES]
    writer.writerow(["microservice", *(item[0] for item in header)])
    writer.writerow(["metric", *(item[1] for item in header)])
    writer.writerow(["statistic", *(item[2] for item in header)])
    writer.writerow(["unix_timestamp", *([""] * len(header))])
    for i, timestamp in enumerate(timestamps):
        cells = [f"{timestamp}.0"]
        for node, metric, _statistic in header:
            faulty = faulty_from is not None and node == faulty_node and timestamp >= faulty_from
            if metric == "latency":
                cells.append(900 if faulty else 50 + i % 5)
            elif metric == "requests":
                cells.append(100 + (i % 7) * 3)
            else:
                cells.append(80.0 if faulty else 99.5 + (i % 3) * 0.2)
        writer.writerow(cells)
    path.write_text(output.getvalue(), encoding="utf-8")


def make_dataset(directory) -> Path:
    root = Path(directory) / "dataset"
    scenario = root / "low_traffic"
    write_metrics(scenario / "noissue" / "metrics.csv", [START + 300 * i for i in range(100)])
    issues = [("train", "issue_0", NODES[1]), ("test", "issue_0", NODES[1]),
              ("test", "issue_1", NODES[1]), ("test", "issue_2", NODES[0])]
    for number, (split, name, node) in enumerate(issues):
        first = START + 100_000 * (number + 1)
        inject = first + 300 + 5  # inside the second window
        folder = scenario / split / name
        write_metrics(folder / "metrics.csv", [first + 300 * i for i in range(5)],
                      faulty_from=first + 600, faulty_node=node)
        (folder / "target.json").write_text(json.dumps({
            "target": {"node": "PetSite", "metric": "latency", "agg": "Average", "timestamp": inject},
            "root_cause": {"node": node, "metric": None}, "metadata": {},
        }), encoding="utf-8")
    return root


class PetshopBenchmarkTests(SimpleTestCase):
    def test_reader_skips_index_name_row_and_maps_preferred_statistics(self):
        with tempfile.TemporaryDirectory() as directory:
            root = make_dataset(directory)
            columns, rows = read_metrics(root / "low_traffic" / "noissue" / "metrics.csv")
        self.assertEqual(len(rows), 100)
        mapped = map_columns(columns, NODES[1])
        self.assertEqual({field: source for field, (_, source) in mapped.items()}, {
            "request_count": "requests.Sum", "latency_p95_ms": "latency.p95",
            "error_rate": "availability.Average",
        })
        features = build_features(rows[:2], mapped, percent=True)
        self.assertAlmostEqual(features[0].error_rate, 0.005)
        self.assertIsNone(features[0].cpu_average)
        self.assertNotIn("rolling_15m.latency_p95_ms.mean", features[0].feature_values)
        self.assertIn("rolling_15m.latency_p95_ms.mean", features[1].feature_values)

    def test_window_containing_injection_and_later_are_faults(self):
        with tempfile.TemporaryDirectory() as directory:
            root = make_dataset(directory)
            columns, rows = read_metrics(root / "low_traffic" / "test" / "issue_0" / "metrics.csv")
            inject = json.loads((root / "low_traffic" / "test" / "issue_0" / "target.json").read_text())["target"]["timestamp"]
        features = build_features(rows, map_columns(columns, NODES[1]), percent=True, inject_at=inject)
        self.assertEqual([row.label for row in features], [0, 1, 1, 1, 1])

    def test_fits_on_noissue_only_and_scores_every_issue_of_the_node(self):
        recorded = []
        original = petshop_benchmark.fit_isolation_components

        def spy(rows, *, calibration_rows):
            recorded.append((rows, calibration_rows))
            return original(rows, calibration_rows=calibration_rows)

        with tempfile.TemporaryDirectory() as directory:
            root = make_dataset(directory)
            with mock.patch.object(petshop_benchmark, "fit_isolation_components", side_effect=spy):
                report = benchmark_petshop(root, scenario="low_traffic", node=NODES[1])
        fit_rows, calibration_rows = recorded[0]
        self.assertEqual((len(fit_rows), len(calibration_rows)), (80, 20))
        self.assertLess(fit_rows[-1].window_start, calibration_rows[0].window_start)
        self.assertEqual({row.label for row in (*fit_rows, *calibration_rows)}, {0})
        self.assertEqual(report["issues"], {"train": 1, "test": 2})
        self.assertEqual(report["availability_scale"], "percent")
        self.assertEqual((report["test_normal_windows"], report["test_fault_windows"]), (3, 12))
        self.assertEqual(report["authors_test_split"]["test_fault_windows"], 8)
        self.assertNotIn("cpu_average", report["selected_features"])
        self.assertEqual(report["case_level"]["test_cases"], 3)
        self.assertIn("baseline_robust_z", report)

    def test_structure_only_does_not_fit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = make_dataset(directory)
            with mock.patch.object(petshop_benchmark, "fit_isolation_components") as fit:
                report = describe_petshop_structure(root, scenario="low_traffic")
        fit.assert_not_called()
        self.assertEqual(report["noissue_rows"], 100)
        self.assertEqual(report["root_nodes"][NODES[1]]["issues"], {"train": 1, "test": 2})
        self.assertEqual(report["root_nodes"][NODES[0]]["fault_windows"], 4)

    def test_unknown_scenario_and_missing_node_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = make_dataset(directory)
            with self.assertRaisesMessage(ValueError, "petshop_unknown_scenario"):
                benchmark_petshop(root, scenario="../low_traffic", node=NODES[1])
            with self.assertRaisesMessage(ValueError, "petshop_insufficient_metric_coverage"):
                benchmark_petshop(root, scenario="low_traffic", node="missing-node")

    def test_command_prints_report(self):
        with tempfile.TemporaryDirectory() as directory:
            root = make_dataset(directory)
            output = io.StringIO()
            call_command("benchmark_petshop", str(root), scenario="low_traffic", node=NODES[1], stdout=output)
        self.assertIn('"benchmark": "PetShop"', output.getvalue())
