"""One-time move of a database created under the old `demo` app label to `sentinel`.

The app was called `demo` until 2026-12. Django cannot detect an app rename, so a
database from that time keeps `demo_*` tables, `demo` content types and a `demo`
migration history. This command renames those objects in one transaction so that the
database looks as if it had always been `sentinel`:

1. tables `demo_<model>` -> `sentinel_<model>`
2. `Meta.indexes` whose names Django derives from the table name
3. sequences of auto-increment keys (PostgreSQL)
4. `django_content_type.app_label`
5. `django_migrations` rows of `demo` move to `demo_archived` (kept for `--reverse`)

After it, `entrypoint.sh` regenerates the `sentinel` migrations and runs
`migrate --fake-initial`. A fresh database (no `demo_*` table) and an already moved one
are left alone, so the command is safe to run on every start. Only object names and
counts are printed, never row data.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from django.apps import apps
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.migrations.recorder import MigrationRecorder

APP = "sentinel"
OLD = "demo"
ARCHIVED = "demo_archived"


class _MetaAs:
    """A model's options with another table name, for computing index names."""

    def __init__(self, meta, db_table: str):
        self._meta = meta
        self.db_table = db_table

    def get_field(self, name):
        return self._meta.get_field(name)


class _ModelAs:
    def __init__(self, model, db_table: str):
        self._meta = _MetaAs(model._meta, db_table)


def table_for(model, label: str) -> str:
    """The table name the model would have under ``label``."""
    return f"{label}_{model._meta.db_table.removeprefix(APP + '_')}"


def index_name(index, model, table: str) -> str:
    """The name Django gives an unnamed ``Meta.indexes`` entry on ``table``."""
    clone = index.clone()
    clone.set_name_with_model(_ModelAs(model, table))
    return clone.name


@dataclass
class Plan:
    source: str
    target: str
    tables: list = field(default_factory=list)  # (model, source_table, target_table)
    indexes: list = field(default_factory=list)  # (model, index, source_name, target_name)
    sequences: list = field(default_factory=list)  # (source_name, target_name)
    content_types: int = 0
    migrations: int = 0

    def empty(self) -> bool:
        return not (self.tables or self.indexes or self.sequences or self.content_types or self.migrations)


def unnamed_indexes(model):
    """``Meta.indexes`` entries whose name Django derived from the table name."""
    return [index for index in model._meta.indexes if index.name == index_name(index, model, model._meta.db_table)]


def build_plan(reverse: bool) -> Plan:
    source, target = (APP, OLD) if reverse else (OLD, APP)
    models = list(apps.get_app_config(APP).get_models())
    existing = set(connection.introspection.table_names())
    source_tables = {model: table_for(model, source) for model in models}
    target_tables = {model: table_for(model, target) for model in models}
    have_source = [model for model in models if source_tables[model] in existing]
    have_target = [model for model in models if target_tables[model] in existing]

    plan = Plan(source=source, target=target)
    if have_source and have_target:
        raise CommandError(
            f"mixed_state: {len(have_source)} {source}_* and {len(have_target)} {target}_* tables exist; "
            "restore the backup or finish by hand"
        )
    if have_source and len(have_source) != len(models):
        missing = sorted(source_tables[model] for model in models if model not in have_source)
        raise CommandError(f"incomplete_source: missing tables {', '.join(missing)}")

    if have_source:
        plan.tables = [(model, source_tables[model], target_tables[model]) for model in models]
        with connection.cursor() as cursor:
            for model in models:
                constraints = connection.introspection.get_constraints(cursor, source_tables[model])
                for index in unnamed_indexes(model):
                    old_name = index_name(index, model, source_tables[model])
                    new_name = index_name(index, model, target_tables[model])
                    if old_name not in constraints:
                        raise CommandError(f"index_not_found: {old_name} on {source_tables[model]}")
                    plan.indexes.append((model, index, old_name, new_name))
                if connection.vendor == "postgresql":
                    pk = model._meta.pk
                    if pk.get_internal_type() in ("AutoField", "BigAutoField", "SmallAutoField"):
                        cursor.execute("SELECT pg_get_serial_sequence(%s, %s)", [source_tables[model], pk.column])
                        sequence = cursor.fetchone()[0]
                        wanted = f"{target_tables[model]}_{pk.column}_seq"
                        if sequence and sequence.split(".")[-1].strip('"') != wanted:
                            plan.sequences.append((sequence, wanted))

    plan.content_types = ContentType.objects.filter(app_label=source).count()
    if reverse:
        plan.migrations = MigrationRecorder.Migration.objects.filter(app__in=(APP, ARCHIVED)).count()
    else:
        plan.migrations = MigrationRecorder.Migration.objects.filter(app=OLD).count() if have_source else 0
    if not have_source:
        # Fresh database or already moved: content types and history need nothing.
        plan.content_types = 0
        plan.migrations = 0
    return plan


def apply_plan(plan: Plan, reverse: bool) -> None:
    # One transaction: the schema editor opens it (and, on SQLite, turns off foreign-key
    # checks before it), and the bookkeeping updates run inside the same block.
    with connection.schema_editor(atomic=True) as editor:
        if reverse:
            # Index names are computed against the current table, so rename them first.
            for model, index, old_name, new_name in plan.indexes:
                editor.rename_index(model, _named(index, old_name), _named(index, new_name))
            for model, old_table, new_table in plan.tables:
                editor.alter_db_table(model, old_table, new_table)
        else:
            for model, old_table, new_table in plan.tables:
                editor.alter_db_table(model, old_table, new_table)
            for model, index, old_name, new_name in plan.indexes:
                editor.rename_index(model, _named(index, old_name), _named(index, new_name))
        for old_name, new_name in plan.sequences:
            editor.execute(f"ALTER SEQUENCE {old_name} RENAME TO {editor.quote_name(new_name)}")
        if plan.content_types:
            conflict = ContentType.objects.filter(app_label=plan.target).exists()
            if conflict:
                raise CommandError(f"content_type_conflict: {plan.target} content types already exist")
            ContentType.objects.filter(app_label=plan.source).update(app_label=plan.target)
            ContentType.objects.clear_cache()
        recorder = MigrationRecorder.Migration.objects
        if reverse:
            recorder.filter(app=APP).delete()
            recorder.filter(app=ARCHIVED).update(app=OLD)
        elif plan.migrations:
            recorder.filter(app=ARCHIVED).delete()
            recorder.filter(app=OLD).update(app=ARCHIVED)


def _named(index, name: str):
    clone = index.clone()
    clone.name = name
    return clone


class Command(BaseCommand):
    help = (
        "Move a database created under the old `demo` app label to `sentinel` (tables, indexes, "
        "sequences, content types, migration history). Idempotent; a fresh database is left alone."
    )

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Print the plan and change nothing.")
        parser.add_argument("--reverse", action="store_true", help="Move a `sentinel` database back to `demo`.")

    def handle(self, *args, dry_run=False, reverse=False, **options):
        plan = build_plan(reverse)
        if plan.empty():
            self.stdout.write(f"rename_demo_app: nothing to do ({plan.source} -> {plan.target})")
            return
        for _, old_table, new_table in plan.tables:
            self.stdout.write(f"table {old_table} -> {new_table}")
        for _, _, old_name, new_name in plan.indexes:
            self.stdout.write(f"index {old_name} -> {new_name}")
        for old_name, new_name in plan.sequences:
            self.stdout.write(f"sequence {old_name} -> {new_name}")
        self.stdout.write(f"content types {plan.source} -> {plan.target}: {plan.content_types}")
        self.stdout.write(f"migration rows to move: {plan.migrations}")
        if dry_run:
            self.stdout.write("rename_demo_app: dry run, nothing changed")
            return
        apply_plan(plan, reverse)
        self.stdout.write(self.style.SUCCESS(
            f"rename_demo_app: {plan.source} -> {plan.target} done "
            f"({len(plan.tables)} tables, {len(plan.indexes)} indexes, {len(plan.sequences)} sequences)"
        ))
