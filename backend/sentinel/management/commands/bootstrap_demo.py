"""Connect the demo system to SentinelAI the way any customer connects (spec demo-services-decoupling).

    manage.py bootstrap_demo --service-map service-map.json --fault-targets fault-targets.json
    manage.py bootstrap_demo --issue-key

The demo system ships both files. The command replaces the demo project's service map and
fault targets (both audited). With ``--issue-key`` it also creates a demo ingestion key and
prints it once, for the demo's own ``.env`` (``SENTINEL_INGEST_KEY``); only its hash is
stored. Running it again is safe; a new key is issued only when asked.
"""

import json

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from sentinel import audit
from sentinel.faults.targets import FaultTargetInvalid, replace_fault_targets
from sentinel.models import IngestionKey
from sentinel.workspaces.scope import demo_workspace
from sentinel.workspaces.service_map import ServiceMapInvalid, replace_service_map

KEY_LABEL = "demo-stack"


def _read(path: str, field: str) -> list:
    try:
        with open(path, encoding="utf-8") as handle:
            document = json.load(handle)
    except (OSError, ValueError) as error:
        raise CommandError(f"{field}_file_unreadable") from error
    if not isinstance(document, dict) or not isinstance(document.get(field), list):
        raise CommandError(f"{field}_file_invalid")
    return document[field]


class Command(BaseCommand):
    help = "Load the demo system's service map and fault targets; optionally issue its ingestion key."

    def add_arguments(self, parser):
        parser.add_argument("--service-map", help="The demo system's service-map.json")
        parser.add_argument("--fault-targets", help="The demo system's fault-targets.json")
        parser.add_argument("--issue-key", action="store_true", help="Create a demo ingestion key and print it once")

    def handle(self, *args, **options):
        if not (options["service_map"] or options["fault_targets"] or options["issue_key"]):
            raise CommandError("nothing_to_do: pass --service-map, --fault-targets or --issue-key")
        workspace = demo_workspace()
        services = _read(options["service_map"], "services") if options["service_map"] else None
        targets = _read(options["fault_targets"], "targets") if options["fault_targets"] else None
        token = None
        try:
            with transaction.atomic():
                if services is not None:
                    counts = replace_service_map(workspace, services)
                    audit.record("service_map.changed", workspace=workspace, target=workspace, summary=counts)
                    self.stdout.write(f"service map: {counts['services']} services, {counts['edges']} dependencies")
                if targets is not None:
                    count = replace_fault_targets(workspace, targets)
                    audit.record("fault.targets_changed", workspace=workspace, target=workspace, summary={"targets": count})
                    self.stdout.write(f"fault targets: {count}")
                if options["issue_key"]:
                    key, token = IngestionKey.issue(workspace, label=KEY_LABEL)
                    audit.record("key.created", workspace=workspace, target=key,
                                 summary={"prefix": key.prefix, "label": key.label})
        except (ServiceMapInvalid, FaultTargetInvalid) as error:
            raise CommandError(str(error)) from error
        if len(settings.FAULT_CONTROL_SECRET or "") < 32:
            self.stderr.write("warning: SENTINEL_FAULT_CONTROL_SECRET is not set (32+ characters); fault experiments stay disabled")
        if token:
            self.stdout.write("Add this line to the demo system's .env. It is shown only once:")
            self.stdout.write(f"SENTINEL_INGEST_KEY={token}")
