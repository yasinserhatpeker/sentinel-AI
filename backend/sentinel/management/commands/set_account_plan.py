"""Change the plan of every project an account owns. There is no payment flow; this is the administrator path."""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from sentinel.models import PLAN_PROJECT_LIMIT, Workspace, WorkspaceMembership


class Command(BaseCommand):
    help = "Set the plan of all projects owned by the account with this email: free, premium or enterprise."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("plan", choices=[choice for choice, _ in Workspace.Plan.choices])

    def handle(self, *args, email, plan, **options):
        user = get_user_model().objects.filter(email__iexact=email.strip()).first()
        if user is None:
            raise CommandError("account_not_found")
        with transaction.atomic():
            owned = WorkspaceMembership.objects.filter(user=user, role=WorkspaceMembership.Role.OWNER).values_list("workspace_id", flat=True)
            updated = Workspace.objects.filter(pk__in=list(owned)).update(plan=plan)
        limit = PLAN_PROJECT_LIMIT[plan]
        self.stdout.write(f"plan={plan} projects={updated} project_limit={'unlimited' if limit is None else limit}")
