import csv
import io
import tempfile
import zipfile
from pathlib import Path

from unittest import mock

from django.core.management import call_command
from django.test import SimpleTestCase

from sentinel.detection.benchmarks import rcaeval as rcaeval_benchmark
from sentinel.detection.benchmarks.rcaeval import (
    _case_features, benchmark_rcaeval, benchmark_re1_ob, describe_rcaeval_structure,
)

RE1_OB_REPORT_KEYS = {
    "benchmark", "service", "split", "window_seconds", "mapped_fields", "selected_features",
    "mapping_note", "fit_normal_windows", "calibration_normal_windows", "calibration_alert_rate",
    "test_normal_windows", "test_fault_windows", "true_positive", "false_positive",
    "false_negative", "true_negative", "precision", "recall", "f1_score",
}


def make_subset_archive(directory, *, subset, services, faults=("cpu", "delay"), repeats=5, metric_file="simple_data.csv"):
    """Every service column is present in every case; memory in MB equals the repetition."""

    path = Path(directory) / f"{subset}.zip"
    with zipfile.ZipFile(path, "w") as archive:
        for root in services:
            for fault in faults:
                for repeat in range(1, repeats + 1):
                    prefix = f"{subset}/{root}_{fault}/{repeat}/"
                    archive.writestr(prefix + "inject_time.txt", "1800")
                    output = io.StringIO()
                    columns = ["time"]
                    for service in services:
                        columns += [f"{service}_cpu", f"{service}_mem", f"{service}_workload", f"{service}_latency-90"]
                    writer = csv.writer(output)
                    writer.writerow(columns)
                    for timestamp in range(3600):
                        row = [timestamp]
                        for service in services:
                            faulty = service == root and timestamp >= 1800
                            row += [10 + (timestamp // 300) % 3 + (80 if faulty else 0), repeat * 1024 * 1024,
                                    20 + repeat + (timestamp // 300) % 2,
                                    0.5 if faulty else 0.01 + 0.001 * ((timestamp // 300) % 4)]
                        writer.writerow(row)
                    archive.writestr(prefix + metric_file, output.getvalue())
                    # Raw-named file with no mappable columns; must never be read.
                    archive.writestr(prefix + metric_file.removeprefix("simple_"), "time,raw_column\n0,1\n")
    return path


class RcaevalBenchmarkTests(SimpleTestCase):
    def make_archive(self, directory, *, with_cpu=True):
        path = Path(directory) / "RE1-OB.zip"
        with zipfile.ZipFile(path, "w") as archive:
            for fault in ("cpu", "mem", "disk", "delay", "loss"):
                for repeat in range(1, 6):
                    prefix = f"RE1-OB/adservice_{fault}/{repeat}/"
                    archive.writestr(prefix + "inject_time.txt", "1800")
                    output = io.StringIO()
                    columns = ["time", "adservice_mem", "adservice_load", "adservice_latency"]
                    if with_cpu:
                        columns.append("adservice_cpu")
                    writer = csv.DictWriter(output, fieldnames=columns)
                    writer.writeheader()
                    for timestamp in range(3600):
                        values = {"time": timestamp, "adservice_mem": 100000000,
                                  "adservice_load": 20 + repeat, "adservice_latency": 0.01 if timestamp < 1800 else 0.5}
                        if with_cpu:
                            values["adservice_cpu"] = 10 + (timestamp // 300) % 3
                        writer.writerow(values)
                    archive.writestr(prefix + "data.csv", output.getvalue())
        return path

    def test_case_adapter_uses_only_complete_windows_and_converts_units(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.make_archive(directory)
            with zipfile.ZipFile(path) as archive:
                rows, coverage = _case_features(archive, "RE1-OB/adservice_cpu/1/data.csv", "adservice")
        self.assertEqual(len(rows), 12)
        self.assertEqual(sum(row.label for row in rows), 6)
        self.assertAlmostEqual(rows[0].latency_p95_ms, 10)
        self.assertAlmostEqual(rows[-1].latency_p95_ms, 500)
        self.assertIn("cpu_average", coverage)

    def test_disjoint_repeats_produce_labelled_report_without_database(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.make_archive(directory)
            report = benchmark_re1_ob(path, service="adservice")
        self.assertEqual(report["fit_normal_windows"], 90)
        self.assertEqual(report["calibration_normal_windows"], 30)
        self.assertEqual(report["test_normal_windows"], 30)
        self.assertEqual(report["test_fault_windows"], 30)
        self.assertGreaterEqual(report["f1_score"], 0)
        self.assertLessEqual(report["f1_score"], 1)

    def test_adapter_rejects_incompatible_metric_columns(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("RE1-OB/adservice_cpu/1/inject_time.txt", "1800")
                archive.writestr("RE1-OB/adservice_cpu/1/data.csv", "time,adservice_cpu\n0,10\n")
            with zipfile.ZipFile(path) as archive:
                with self.assertRaisesMessage(ValueError, "external_case_insufficient_metric_coverage"):
                    _case_features(archive, "RE1-OB/adservice_cpu/1/data.csv", "adservice")

    def test_default_re1_ob_report_keeps_its_original_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.make_archive(directory)
            report = benchmark_re1_ob(path, service="adservice")
            same = benchmark_rcaeval(path, service="adservice")
        self.assertEqual(set(report), RE1_OB_REPORT_KEYS)
        self.assertEqual(report, same)
        self.assertEqual(report["benchmark"], "RCAEval RE1-OB")

    def test_unknown_subset_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.make_archive(directory)
            with self.assertRaisesMessage(ValueError, "external_benchmark_unknown_subset"):
                benchmark_rcaeval(path, service="adservice", subset="RE3-OB")

    def test_subset_selects_prefix_and_metric_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = make_subset_archive(directory, subset="RE2-SS", services=("carts", "orders", "user", "payment"),
                                       repeats=3, metric_file="simple_metrics.csv")
            report = benchmark_rcaeval(path, service="carts", subset="RE2-SS")
            with self.assertRaisesMessage(ValueError, "external_benchmark_missing_cases"):
                benchmark_rcaeval(path, service="carts", subset="RE2-TT")
        self.assertEqual(report["benchmark"], "RCAEval RE2-SS")
        self.assertEqual(report["case_pool"], "all")
        self.assertEqual(len(report["folds"]), 1)
        self.assertEqual(report["folds"][0]["fit_repeats"], [1])
        self.assertEqual(report["folds"][0]["calibration_repeat"], 2)
        self.assertEqual(report["folds"][0]["test_repeat"], 3)
        # Four roots x two faults x six pre-injection windows from repetition 1 only.
        self.assertEqual(report["fit_normal_windows"], 48)
        self.assertEqual(report["test_fault_windows"], 12)
        self.assertEqual(report["all_case_normal_windows"], 48)

    def test_rotation_tests_each_case_once_and_never_fits_on_test_or_fault_windows(self):
        recorded = []
        original = rcaeval_benchmark.fit_isolation_components

        def spy(rows, *, calibration_rows):
            recorded.append((
                {row.memory_average_mb for row in rows}, {row.memory_average_mb for row in calibration_rows},
                {row.label for row in (*rows, *calibration_rows)}, len(rows), len(calibration_rows),
            ))
            return original(rows, calibration_rows=calibration_rows)

        with tempfile.TemporaryDirectory() as directory:
            path = make_subset_archive(directory, subset="RE1-SS", services=("carts", "orders"))
            with mock.patch.object(rcaeval_benchmark, "fit_isolation_components", side_effect=spy):
                report = benchmark_rcaeval(path, service="carts", subset="RE1-SS", rotate=True)
        self.assertEqual(len(report["folds"]), 5)
        self.assertEqual(sorted(fold["test_repeat"] for fold in report["folds"]), [1, 2, 3, 4, 5])
        for fold, (fit_repeats, calibration_repeats, labels, fit_count, calibration_count) in zip(report["folds"], recorded):
            self.assertEqual(fit_repeats, set(map(float, fold["fit_repeats"])))
            self.assertEqual(calibration_repeats, {float(fold["calibration_repeat"])})
            self.assertNotIn(float(fold["test_repeat"]), fit_repeats | calibration_repeats)
            self.assertEqual(labels, {0})
            # Pre-injection windows of both roots' cases: 3 repetitions x 4 cases x 6 windows.
            self.assertEqual((fit_count, calibration_count), (72, 24))
        # carts owns 2 faults x 5 repetitions x (6 normal + 6 fault) windows, each tested once.
        self.assertEqual(report["test_normal_windows"], 60)
        self.assertEqual(report["test_fault_windows"], 60)
        self.assertEqual(report["all_case_normal_windows"], 120)
        self.assertLessEqual(report["all_case_false_alerts"], report["all_case_normal_windows"])

    def test_structure_only_counts_without_fitting(self):
        with tempfile.TemporaryDirectory() as directory:
            path = make_subset_archive(directory, subset="RE1-TT", services=("ts-auth-service", "ts-order-service"))
            with mock.patch.object(rcaeval_benchmark, "fit_isolation_components") as fit:
                report = describe_rcaeval_structure(path, service="ts-auth-service", subset="RE1-TT")
        fit.assert_not_called()
        self.assertEqual(report["services"], ["ts-auth-service", "ts-order-service"])
        self.assertEqual(report["case_count"], 20)
        self.assertEqual(report["service_case_count"], 10)
        self.assertEqual(report["pool_normal_windows"], 120)
        self.assertEqual(report["service_fault_windows"], 60)
        self.assertEqual(len(report["mapped_fields"]), 4)

    def test_missing_repetition_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            source = make_subset_archive(directory, subset="RE1-SS", services=("carts", "orders"))
            target = Path(directory) / "partial.zip"
            with zipfile.ZipFile(source) as full, zipfile.ZipFile(target, "w") as partial:
                for item in full.namelist():
                    if not item.startswith("RE1-SS/orders_cpu/5/"):
                        partial.writestr(item, full.read(item))
            with self.assertRaisesMessage(ValueError, "external_benchmark_missing_repeats"):
                benchmark_rcaeval(target, service="carts", subset="RE1-SS", rotate=True)

    def test_command_accepts_subset_and_rotation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = make_subset_archive(directory, subset="RE1-SS", services=("carts", "orders"))
            output = io.StringIO()
            call_command("benchmark_rcaeval", str(path), service="carts", subset="RE1-SS", rotate=True, stdout=output)
        self.assertIn('"subset": "RE1-SS"', output.getvalue())

    def test_extended_report_adds_case_level_fault_breakdown_and_baseline(self):
        with tempfile.TemporaryDirectory() as directory:
            path = make_subset_archive(directory, subset="RE1-SS", services=("carts", "orders"))
            report = benchmark_rcaeval(path, service="carts", subset="RE1-SS", rotate=True, contamination=0.02)
        self.assertEqual(report["contamination"], 0.02)
        self.assertEqual(report["case_level"]["test_cases"], 10)
        self.assertEqual(set(report["by_fault"]), {"cpu", "delay"})
        self.assertEqual(sum(item["test_cases"] for item in report["by_fault"].values()), 10)
        self.assertIn("f1_score", report["baseline_robust_z"])
        self.assertEqual(len(report["f1_95_interval"]), 2)

    def test_contamination_is_passed_to_the_trainer_and_validated(self):
        original = rcaeval_benchmark.fit_isolation_components
        with tempfile.TemporaryDirectory() as directory:
            path = self.make_archive(directory)
            with mock.patch.object(rcaeval_benchmark, "fit_isolation_components", side_effect=original) as fit:
                report = benchmark_rcaeval(path, service="adservice", contamination=0.02)
            with self.assertRaisesMessage(ValueError, "external_benchmark_invalid_contamination"):
                benchmark_rcaeval(path, service="adservice", contamination=0.6)
        self.assertEqual(fit.call_args.kwargs["contamination"], 0.02)
        self.assertIn("case_level", report)
