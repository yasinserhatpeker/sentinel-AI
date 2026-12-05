"""Change a workspace's plan. There is no payment flow; this is the administrator path."""

from django.core.management.base import BaseCommand, CommandError

from demo.models import Workspace


class Command(BaseCommand):
    help = "Set the plan of a workspace by slug: free, premium or enterprise."

    def add_arguments(self, parser):
        parser.add_argument("slug")
        parser.add_argument("plan", choices=[choice for choice, _ in Workspace.Plan.choices])

    def handle(self, *args, slug, plan, **options):
        updated = Workspace.objects.filter(slug=slug).update(plan=plan)
        if not updated:
            raise CommandError("workspace_not_found")
        workspace = Workspace.objects.get(slug=slug)
        limit = workspace.service_limit
        self.stdout.write(f"{slug}: plan={plan} service_limit={'unlimited' if limit is None else limit}")
