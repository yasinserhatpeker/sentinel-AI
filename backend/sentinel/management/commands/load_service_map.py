"""Load a project's service map from a JSON file (spec demo-services-decoupling).

    manage.py load_service_map <workspace-slug> service-map.json
    manage.py load_service_map <workspace-slug> - < service-map.json

The file is ``{"services": [{"service": "...", "description": "...", "depends_on": ["..."]}]}``.
The whole map is replaced. Monitored systems (the demo included) ship their own file.
"""

import json
import sys

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from sentinel import audit
from sentinel.models import Workspace
from sentinel.workspaces.service_map import ServiceMapInvalid, replace_service_map


class Command(BaseCommand):
    help = "Replace a project's service map from a JSON file."

    def add_arguments(self, parser):
        parser.add_argument("workspace")
        parser.add_argument("path", help="JSON file, or - for standard input")

    def handle(self, *args, **options):
        workspace = Workspace.objects.filter(slug=options["workspace"]).first()
        if workspace is None:
            raise CommandError("workspace_not_found")
        try:
            raw = sys.stdin.read() if options["path"] == "-" else open(options["path"], encoding="utf-8").read()
            document = json.loads(raw)
        except (OSError, ValueError) as error:
            raise CommandError("service_map_file_unreadable") from error
        if not isinstance(document, dict):
            raise CommandError("service_map_invalid")
        try:
            with transaction.atomic():
                counts = replace_service_map(workspace, document.get("services"))
                audit.record("service_map.changed", actor=None, workspace=workspace, target=workspace, summary=counts)
        except ServiceMapInvalid as error:
            raise CommandError(str(error)) from error
        self.stdout.write(f"{workspace.slug}: {counts['services']} services, {counts['edges']} dependencies")
