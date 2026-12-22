"""Every active matching rule and source order does what its invented cases say, on each engine, through the merge a load runs."""

import importlib.util
from contextlib import contextmanager
from pathlib import Path

import pytest
from sqlalchemy import MetaData

from bezalel.mastering import store as stores
from bezalel.mastering.store import open_store
from bezalel.rules import files

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("exercise_rules", ROOT / "skills/exercise-rules/scripts/exercise_rules.py")
exercise = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exercise)


def test_every_matching_rule_and_source_order_gives_its_written_answers(database_factory):
    cases = files.load(ROOT / "tests/fixtures/rule-cases/finance.yaml")
    with database_factory() as (owner, runtime, role):
        if owner.dialect.name == "mssql":
            pytest.skip("Mastering runs on PostgreSQL and MySQL")
        stores.install(owner, runtime_role=role)
        tables = MetaData()
        tables.reflect(owner, schema=stores.SCHEMA if owner.dialect.name == "postgresql" else None)

        @contextmanager
        def fresh():
            """One database for all the cases, emptied before each."""
            with owner.begin() as connection:
                for table in reversed(tables.sorted_tables):
                    connection.execute(table.delete())
            db = open_store(runtime)
            try:
                yield db
            finally:
                db.rollback()
                db.close()

        results = exercise.stored(cases, files.policy(), fresh)
    print(exercise.report(results))
    assert [each for each in results if each.status in (exercise.WRONG, exercise.NO_CASE)] == []
