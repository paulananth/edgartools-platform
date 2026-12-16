"""The catalog describes the rules' datasets; the Change Journal is plumbing and is not in it."""
import json

from bezalel.rules import catalog, files


def test_the_plan_of_the_assembled_rules_names_no_change_journal():
    plan = catalog.plan(files.INSTALL / "rules")

    assert plan["tables"]
    names = {table["name"] for table in plan["tables"]}
    schemas = {table["databaseSchema"] for table in plan["tables"]}
    assert "processed_files" not in names and not any(".journal." in schema for schema in schemas)
    assert "change_journal" not in json.dumps(plan) and "Change Journal" not in json.dumps(plan)
