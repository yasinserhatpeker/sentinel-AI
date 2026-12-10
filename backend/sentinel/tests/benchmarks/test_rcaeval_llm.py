import io
import json
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.test import SimpleTestCase

from sentinel.detection.benchmarks.rcaeval_llm import case_context, case_minutes, rule_root, sample_cases
from sentinel.incidents.analysis import _free_provider_context

INJECT = 1_700_000_000


def _csv(root: str) -> str:
    services = ("carts", "orders")
    header = ["time"] + [f"{service}_{suffix}" for service in services for suffix in ("cpu", "mem", "workload", "latency-90")]
    lines = [",".join(header)]
    for second in range(-15 * 60, 10 * 60):
        wobble = (second % 7) * 0.01
        row = [str(INJECT + second)]
        for service in services:
            cpu, latency = 5 + wobble, 0.040 + wobble / 100
            if second >= 0 and service == root:
                cpu = 90 + wobble
            if second >= 120 and service != root:
                latency = 0.200 + wobble / 100  # the caller slows two minutes later
            row += [f"{cpu}", f"{(80 + wobble) * 1024 * 1024}", f"{10 + wobble}", f"{latency}"]
        lines.append(",".join(row))
    return "\n".join(lines)


def archive(path: Path, roots=(("carts", "cpu"),), repeats=(1,)) -> Path:
    with zipfile.ZipFile(path, "w") as target:
        for root, fault in roots:
            for repeat in repeats:
                folder = f"RE2-SS/{root}_{fault}/{repeat}"
                target.writestr(f"{folder}/simple_metrics.csv", _csv(root))
                target.writestr(f"{folder}/inject_time.txt", str(INJECT))
    return path


class RcaevalLlmTests(SimpleTestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = archive(Path(self.folder.name) / "RE2-SS.zip")

    def context(self):
        with zipfile.ZipFile(self.path) as source:
            return case_context(case_minutes(source, "RE2-SS/carts_cpu/1/simple_metrics.csv", 40_000_000))

    def test_case_becomes_an_incident_with_onset_and_harmful_deviations_only(self):
        context = self.context()
        self.assertEqual(context["services"], ["carts", "orders"])
        self.assertEqual(context["onset_minutes"], {"carts": 0, "orders": 2})
        first = context["decisions"][0]
        self.assertEqual((first["service"], first["deviations"][0]["metric"]), ("carts", "cpu_average"))
        self.assertTrue(all(dev["normal"] is not None for row in context["decisions"] for dev in row["deviations"]))
        self.assertLessEqual(len(context["decisions"]), 20)
        self.assertEqual(rule_root(context), "carts")

    def test_provider_sees_aliases_and_relative_minutes_only(self):
        provider, _tokens = _free_provider_context(self.context())
        body = json.dumps(provider)
        self.assertNotIn("carts", body)
        self.assertNotIn(str(INJECT), body)
        self.assertEqual(provider["calls"], [])

    def test_sample_is_seeded_spread_and_bounded(self):
        path = archive(Path(self.folder.name) / "many.zip", roots=(("carts", "cpu"), ("orders", "mem")), repeats=(1, 2, 3))
        with zipfile.ZipFile(path) as source:
            first = sample_cases(source, "RE2-SS", 2, seed=3)
            self.assertEqual(first, sample_cases(source, "RE2-SS", 2, seed=3))
            self.assertEqual({name.split("/")[1] for name in first}, {"carts_cpu", "orders_mem"})
            with self.assertRaises(ValueError):
                sample_cases(source, "RE2-SS", 61, seed=3)

    def test_dry_run_scores_the_rule_and_calls_nothing(self):
        output = io.StringIO()
        with patch("sentinel.management.commands.benchmark_rcaeval_llm.call_external_llm") as provider:
            call_command("benchmark_rcaeval_llm", str(self.path), "--subset", "RE2-SS", "--limit", "1", stdout=output)
        provider.assert_not_called()
        self.assertIn("1/1", output.getvalue())

    def test_confirmed_run_asks_raw_and_grounded_and_scores_each(self):
        seen = []

        def provider(context, language):
            seen.append(context)
            return "gemini:test", {"root_service": "orders" if len(seen) == 1 else "carts"}

        output = io.StringIO()
        with patch("sentinel.management.commands.benchmark_rcaeval_llm.call_external_llm", side_effect=provider):
            call_command("benchmark_rcaeval_llm", str(self.path), "--subset", "RE2-SS", "--limit", "1",
                         "--pause", "0", "--confirm-external-calls", "--lang", "en", stdout=output)
        self.assertNotIn("deviations", seen[0]["decisions"][0])
        self.assertIn("deviations", seen[1]["decisions"][0])
        text = output.getvalue()
        self.assertIn("LLM, raw context", text)
        self.assertRegex(text, r"LLM, grounded context\s+1/1")
        self.assertRegex(text, r"LLM, raw context\s+0/1")

    def test_limit_outside_range_is_refused(self):
        with self.assertRaises(CommandError):
            call_command("benchmark_rcaeval_llm", str(self.path), "--subset", "RE2-SS", "--limit", "0", stdout=io.StringIO())
