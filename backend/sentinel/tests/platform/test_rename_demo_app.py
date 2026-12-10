"""The one-time move from the old `demo` app label to `sentinel`."""

from io import StringIO

from django.apps import apps
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.db.migrations.recorder import MigrationRecorder
from django.test import TransactionTestCase
from django.test.utils import CaptureQueriesContext

from sentinel.management.commands.rename_demo_app import ARCHIVED, index_name, table_for, unnamed_indexes
from sentinel.models import Order, Workspace

MODELS = list(apps.get_app_config("sentinel").get_models())


def run(*args) -> str:
    out = StringIO()
    call_command("rename_demo_app", *args, stdout=out)
    return out.getvalue()


def tables() -> set[str]:
    return set(connection.introspection.table_names())


def index_names(table: str) -> set[str]:
    with connection.cursor() as cursor:
        return set(connection.introspection.get_constraints(cursor, table))


class RenameDemoAppTests(TransactionTestCase):
    """Each test starts and ends in the normal `sentinel` state."""

    def setUp(self):
        ContentType.objects.clear_cache()
        for model in MODELS:
            ContentType.objects.get_for_model(model)
        MigrationRecorder(connection).ensure_schema()

    def tearDown(self):
        if table_for(Workspace, "demo") in tables():
            run()  # back to the normal state whatever the test left behind
        MigrationRecorder.Migration.objects.all().delete()

    def make_demo_database(self):
        """Simulate a database created before the rename, with one row and two history rows."""
        Workspace.objects.create(name="Demo", slug="legacy-demo")
        Order.objects.create(reference="ref-1", amount="1.00")
        recorder = MigrationRecorder.Migration.objects
        recorder.create(app="sentinel", name="0001_initial")
        run("--reverse")
        recorder.create(app="demo", name="0001_initial")
        recorder.create(app="demo", name="0002_more")

    def test_fresh_database_is_left_alone(self):
        self.assertIn("nothing to do", run())
        self.assertTrue({model._meta.db_table for model in MODELS} <= tables())

    def test_reverse_produces_the_old_demo_state(self):
        self.make_demo_database()
        present = tables()
        for model in MODELS:
            self.assertIn(table_for(model, "demo"), present)
            self.assertNotIn(model._meta.db_table, present)
            for index in unnamed_indexes(model):
                self.assertIn(index_name(index, model, table_for(model, "demo")), index_names(table_for(model, "demo")))
        self.assertFalse(ContentType.objects.filter(app_label="sentinel").exists())
        self.assertEqual(ContentType.objects.filter(app_label="demo").count(), len(MODELS))

    def test_forward_moves_everything_and_keeps_rows(self):
        self.make_demo_database()
        output = run()
        self.assertIn(f"{len(MODELS)} tables", output)
        present = tables()
        for model in MODELS:
            self.assertIn(model._meta.db_table, present)
            self.assertNotIn(table_for(model, "demo"), present)
            for index in unnamed_indexes(model):
                self.assertIn(index.name, index_names(model._meta.db_table))
        self.assertTrue(Workspace.objects.filter(slug="legacy-demo").exists())
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(ContentType.objects.filter(app_label="sentinel").count(), len(MODELS))
        self.assertFalse(ContentType.objects.filter(app_label="demo").exists())
        history = MigrationRecorder.Migration.objects
        self.assertFalse(history.filter(app="demo").exists())
        self.assertEqual(history.filter(app=ARCHIVED).count(), 2)

    def test_second_run_is_a_no_op(self):
        self.make_demo_database()
        run()
        self.assertIn("nothing to do", run())

    def test_dry_run_changes_nothing(self):
        self.make_demo_database()
        output = run("--dry-run")
        self.assertIn("dry run", output)
        self.assertIn(table_for(Workspace, "demo"), tables())
        self.assertEqual(MigrationRecorder.Migration.objects.filter(app="demo").count(), 2)

    def test_mixed_state_is_refused(self):
        self.make_demo_database()
        with connection.schema_editor() as editor:
            editor.alter_db_table(Order, table_for(Order, "demo"), Order._meta.db_table)
        with self.assertRaisesMessage(CommandError, "mixed_state"):
            run()
        with connection.schema_editor() as editor:
            editor.alter_db_table(Order, Order._meta.db_table, table_for(Order, "demo"))

    def test_empty_database_reads_no_bookkeeping_tables(self):
        # A brand-new database has no django_content_type or django_migrations yet.
        with CaptureQueriesContext(connection) as queries:
            self.assertIn("nothing to do", run())
        touched = " ".join(query["sql"] for query in queries)
        self.assertNotIn("django_content_type", touched)
        self.assertNotIn("django_migrations", touched)
