import csv
import io
import tempfile
import zipfile
from pathlib import Path

from django.test import SimpleTestCase

from demo.detection.rcaeval_benchmark import _case_features, benchmark_re1_ob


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
