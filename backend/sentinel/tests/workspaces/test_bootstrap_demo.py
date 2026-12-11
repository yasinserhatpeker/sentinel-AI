"""bootstrap_demo: the demo system connects like a customer (spec demo-services-decoupling)."""

import json
import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from sentinel.models import AuditEntry, FaultTarget, IngestionKey, ServiceMapEntry, hash_ingestion_secret
from sentinel.tests.helpers import DEMO_FAULT_TARGETS, DEMO_SERVICE_MAP
from sentinel.workspaces.service_map import service_dependencies


@override_settings(FAULT_CONTROL_SECRET="test-fault-control-secret-0123456789")
class BootstrapDemoTests(TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.map = Path(self.folder.name) / "service-map.json"
        self.targets = Path(self.folder.name) / "fault-targets.json"
        self.map.write_text(json.dumps({"services": DEMO_SERVICE_MAP}))
        self.targets.write_text(json.dumps({"targets": DEMO_FAULT_TARGETS}))

    def run_command(self, *args):
        out, err = StringIO(), StringIO()
        call_command("bootstrap_demo", *args, stdout=out, stderr=err)
        return out.getvalue(), err.getvalue()

    def test_loads_map_and_targets_and_is_safe_to_repeat(self):
        for _ in range(2):
            out, err = self.run_command("--service-map", str(self.map), "--fault-targets", str(self.targets))
        self.assertIn("5 services, 4 dependencies", out)
        self.assertEqual(err, "")
        self.assertEqual(ServiceMapEntry.objects.count(), 5)
        self.assertEqual(FaultTarget.objects.count(), 5)
        self.assertEqual(len(service_dependencies()), 4)
        self.assertFalse(IngestionKey.objects.exists())
        self.assertEqual(AuditEntry.objects.filter(action="service_map.changed").count(), 2)
        self.assertEqual(AuditEntry.objects.filter(action="fault.targets_changed").count(), 2)

    def test_key_is_printed_once_and_only_its_hash_is_stored(self):
        out, _ = self.run_command("--issue-key")
        line = next(row for row in out.splitlines() if row.startswith("SENTINEL_INGEST_KEY="))
        token = line.split("=", 1)[1]
        key = IngestionKey.objects.get()
        self.assertEqual(key.label, "demo-stack")
        self.assertEqual(key.secret_hash, hash_ingestion_secret(token.split("_", 2)[2]))
        self.assertNotIn(token, json.dumps(list(AuditEntry.objects.values("summary"))))

    def test_bad_input_changes_nothing(self):
        broken = Path(self.folder.name) / "broken.json"
        broken.write_text(json.dumps({"services": [{"service": "a", "depends_on": ["ghost"]}]}))
        with self.assertRaisesMessage(CommandError, "service_map_dependency_unknown"):
            self.run_command("--service-map", str(broken), "--fault-targets", str(self.targets), "--issue-key")
        with self.assertRaisesMessage(CommandError, "nothing_to_do"):
            self.run_command()
        self.assertFalse(ServiceMapEntry.objects.exists() or FaultTarget.objects.exists() or IngestionKey.objects.exists())

    @override_settings(FAULT_CONTROL_SECRET="")
    def test_warns_when_fault_control_is_not_configured(self):
        _, err = self.run_command("--service-map", str(self.map))
        self.assertIn("SENTINEL_FAULT_CONTROL_SECRET", err)
