"""Register the demo system's fault targets from its own file (spec demo-services-decoupling).

    manage.py load_fault_targets fault-targets.json
    manage.py load_fault_targets - < fault-targets.json

The file is ``{"targets": [{"service", "control_url", "fault_types": [...]}]}``. Targets exist
only in the demo project; requests to them are signed with SENTINEL_FAULT_CONTROL_SECRET.
"""

import json
import sys

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from sentinel import audit

from sentinel.faults.targets import FaultTargetInvalid, replace_fault_targets
from sentinel.workspaces.scope import demo_workspace


class Command(BaseCommand):
    help = "Replace the demo project's fault targets from a JSON file."

    def add_arguments(self, parser):
        parser.add_argument("path", help="JSON file, or - for standard input")

    def handle(self, *args, **options):
        try:
            raw = sys.stdin.read() if options["path"] == "-" else open(options["path"], encoding="utf-8").read()
            document = json.loads(raw)
        except (OSError, ValueError) as error:
            raise CommandError("fault_targets_file_unreadable") from error
        if not isinstance(document, dict):
            raise CommandError("fault_targets_invalid")
        workspace = demo_workspace()
        try:
            with transaction.atomic():
                count = replace_fault_targets(workspace, document.get("targets"))
                audit.record("fault.targets_changed", workspace=workspace, target=workspace, summary={"targets": count})
        except FaultTargetInvalid as error:
            raise CommandError(str(error)) from error
        self.stdout.write(f"demo: {count} fault targets")
