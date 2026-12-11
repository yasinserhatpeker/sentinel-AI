"""Every stored field is documented in docs/security/data-inventory.md (spec demo-services-decoupling)."""

import re
from pathlib import Path

from django.apps import apps
from django.test import SimpleTestCase

INVENTORY = Path(__file__).resolve().parents[4] / "docs" / "security" / "data-inventory.md"


class DataInventoryTests(SimpleTestCase):
    def test_every_model_field_is_listed(self) -> None:
        if not INVENTORY.exists():
            self.skipTest("docs are not mounted in this run")
        text = INVENTORY.read_text()
        sections = dict(re.findall(r"^### (\S+)\n(.*?)(?=^### |\Z)", text, flags=re.S | re.M))
        missing = []
        for model in apps.get_app_config("sentinel").get_models():
            section = sections.get(model._meta.db_table)
            if section is None:
                missing.append(model._meta.db_table)
                continue
            listed = set(re.findall(r"`([a-z0-9_]+)`", section))
            missing += [f"{model._meta.db_table}.{field.name}" for field in model._meta.concrete_fields if field.name not in listed]
        self.assertEqual(missing, [])

    def test_no_table_is_listed_that_does_not_exist(self) -> None:
        if not INVENTORY.exists():
            self.skipTest("docs are not mounted in this run")
        listed = set(re.findall(r"^### (sentinel_\S+)$", INVENTORY.read_text(), flags=re.M))
        self.assertEqual(listed - {model._meta.db_table for model in apps.get_app_config("sentinel").get_models()}, set())
