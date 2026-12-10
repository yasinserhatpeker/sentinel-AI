#!/bin/sh
set -eu

if [ "${1:-}" = "migrate-and-run" ]; then
    # Generated development migrations live in the named Docker volume, never in source.
    if ! python - <<'PY'
from datetime import datetime, timezone
from pathlib import Path
import shutil

source = Path("/app")
target = Path("/app-local")
target.mkdir(parents=True, exist_ok=True)

# The app was called `demo` until 2026-12. Its generated migrations are archived, not
# deleted: `rename_demo_app --reverse` with the previous image needs them back in
# demo/migrations. The new `sentinel` history is generated from the models below.
old_migrations = target / "demo" / "migrations"
migrations = target / "sentinel" / "migrations"
if any(old_migrations.glob("0*.py")) and not any(migrations.glob("0*.py")):
    archive = target / "_archive" / f"demo-migrations-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"
    archive.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(old_migrations), str(archive))
persisted_migrations_exist = any(migrations.glob("0*.py"))

for path in sorted(target.rglob("*"), key=lambda item: len(item.parts), reverse=True):
    if "migrations" in path.parts or "_archive" in path.parts:
        continue
    if path.is_file() or path.is_symlink():
        path.unlink()
    elif path.is_dir():
        try:
            path.rmdir()
        except OSError:
            pass

for child in source.iterdir():
    destination = target / child.name
    if child.is_dir():
        ignore = shutil.ignore_patterns("migrations") if persisted_migrations_exist else None
        shutil.copytree(child, destination, dirs_exist_ok=True, ignore=ignore)
    else:
        shutil.copy2(child, destination)
PY
    then
        # A damaged local development copy must not make the authenticated API
        # unavailable. Keep the database and migration volume intact, and run
        # the current bind-mounted source until the local copy is repaired.
        cd /app
        python manage.py check
        exec python manage.py runserver 0.0.0.0:8000
    fi

    cd /app-local
    python manage.py check
    # Moves a database created under the old `demo` label; a no-op otherwise.
    python manage.py rename_demo_app
    python manage.py makemigrations sentinel --noinput
    # After the move every table already exists, so the regenerated initial
    # migration is recorded as applied instead of run. Fresh databases migrate normally.
    python manage.py migrate --fake-initial --noinput
    python manage.py ensure_local_additive_schema
    python manage.py assign_demo_workspace
    exec python manage.py runserver 0.0.0.0:8000
fi

# Repository policy keeps generated development migrations out of source.  Test
# containers still need a migration state matching the current models, so create
# it only inside the disposable container before Django creates its test database.
if [ "${1:-}" = "python" ] && [ "${2:-}" = "manage.py" ] && [ "${3:-}" = "test" ]; then
    python manage.py makemigrations sentinel --noinput
fi

exec "$@"
