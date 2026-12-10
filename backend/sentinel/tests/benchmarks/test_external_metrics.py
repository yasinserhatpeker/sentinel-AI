from types import SimpleNamespace

from django.test import SimpleTestCase

from sentinel.detection.benchmarks.external_metrics import RobustZBaseline, bootstrap_f1, case_result, summarize
from sentinel.telemetry_pipeline import BASE_FEATURE_FIELDS


def row(latency, requests=100.0):
    values = {field: None for field in BASE_FEATURE_FIELDS}
    values.update(latency_p95_ms=latency, request_count=requests)
    return SimpleNamespace(**values)


class ExternalMetricsTests(SimpleTestCase):
    def test_baseline_flags_a_clear_outlier_only(self):
        normal = [row(50 + i % 5, 100 + i % 7) for i in range(60)]
        baseline = RobustZBaseline(normal[:48], normal[48:])
        self.assertTrue(baseline.predict(row(500)))
        self.assertFalse(baseline.predict(row(52, 103)))

    def test_case_result_reports_detection_delay_and_pre_injection_alarm(self):
        result = case_result(case="c", fault="delay", labels=[0, 1, 1, 1],
                             model=[True, False, True, True], baseline=[False, True, True, False])
        self.assertTrue(result["detected"])
        self.assertEqual(result["detection_delay_windows"], 1)
        self.assertTrue(result["pre_injection_alarm"])
        self.assertEqual(result["model"], {"tp": 2, "fp": 1, "fn": 1, "tn": 0})
        self.assertEqual(result["baseline"], {"tp": 2, "fp": 0, "fn": 1, "tn": 1})

    def test_summary_breaks_down_by_fault_and_bootstrap_is_reproducible(self):
        results = [
            case_result(case="a", fault="cpu", labels=[0, 1], model=[False, True], baseline=[False, False]),
            case_result(case="b", fault="mem", labels=[0, 1], model=[False, False], baseline=[False, True]),
        ]
        summary = summarize(results, 300)
        self.assertEqual(summary["case_level"]["detected_cases"], 1)
        self.assertEqual(summary["case_level"]["median_detection_delay_minutes"], 0)
        self.assertEqual(summary["by_fault"]["cpu"]["recall"], 1.0)
        self.assertEqual(summary["by_fault"]["mem"]["recall"], 0.0)
        self.assertEqual(summary["baseline_robust_z"]["detected_cases"], 1)
        self.assertEqual(bootstrap_f1(results), bootstrap_f1(results))
        low, high = summary["f1_95_interval"]
        self.assertLessEqual(low, high)
