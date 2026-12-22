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


CASES = files.load(ROOT / "tests/fixtures/rule-cases/finance.yaml")


@pytest.fixture
def fresh(database_factory):
    """An empty mastering store each time it is called: one database, emptied before each case."""
    with database_factory() as (owner, runtime, role):
        if owner.dialect.name == "mssql":
            pytest.skip("Mastering runs on PostgreSQL and MySQL")
        stores.install(owner, runtime_role=role)
        tables = MetaData()
        tables.reflect(owner, schema=stores.SCHEMA if owner.dialect.name == "postgresql" else None)

        @contextmanager
        def emptied():
            with owner.begin() as connection:
                for table in reversed(tables.sorted_tables):
                    connection.execute(table.delete())
            db = open_store(runtime)
            try:
                yield db
            finally:
                db.rollback()
                db.close()

        yield emptied


def test_every_matching_rule_and_source_order_gives_its_written_answers(fresh):
    results = exercise.stored(CASES, files.policy(), fresh)
    print(exercise.report(results))
    assert [each for each in results if each.status in (exercise.WRONG, exercise.NO_CASE)] == []


def test_a_matching_rule_or_source_order_that_does_not_do_what_is_written_is_named(fresh):
    creates, joins = CASES["matching"]["ncen-adviser-crd"]
    figi = CASES["matching"]["nport-security-figi"]
    people = next(case for case in CASES["winners"] if case["kind"] == "person")

    def said(rule, cases):
        return [(each.rule, each.status) for each in exercise.matching({rule: cases}, files.policy(), fresh)
                if each.rule.split(" ")[0] == rule]

    assert said("ncen-adviser-crd", [creates, joins]) == [("ncen-adviser-crd", "works")]
    assert said("ncen-adviser-crd", [creates, {**joins, "gives": "creates"}]) == [("ncen-adviser-crd", "does not work")]
    # A record with no identifier waits whether the rule is on or off, so it shows nothing of the rule.
    alone = {"gives": "waits", "record": {**creates["record"], "identifiers": {}}}
    assert said("ncen-adviser-crd", [alone]) == [("ncen-adviser-crd", "does not work")]
    assert said("nport-security-figi", figi) == [("nport-security-figi", "works")]
    assert ("nport-security-figi field_in_set@1", "changes nothing") in said("nport-security-figi", figi[:2])
    swapped = {**people, "order": people["order"][::-1]}
    assert next(exercise.winners([swapped], files.policy(), fresh)).status == "does not work"
    # A 13F filer quotes a FIGI and issues none, so no reading gives it as an identifier.
    quoted = {"gives": "waits", "record": {"source": "sec.thirteenf.securities.v2", "key": "a", "identifiers": {"figi": "BBGZZZZZZZ14"}}}
    with pytest.raises(ValueError, match="issues no figi"):
        said("thirteenf-security-figi", [quoted])
    # One Security written as two, and a Security written with another source's value.
    pair = next(case for case in CASES["together"] if case["says"].startswith("a new CUSIP"))
    apart = [{"of": [body["key"]], "shows": "Invented"} for body in pair["records"]]
    other = [{**pair["masters"][0], "shows": "Another"}]
    assert [next(exercise.together([{**pair, "masters": masters}], files.policy(), fresh)).status
            for masters in (pair["masters"], apart, other)] == ["works", "does not work", "does not work"]
    # A record a steward must decide is not one that only waits.
    review = next(case for case in CASES["together"] if case["says"].startswith("a share class FIGI"))
    waits = [{**master, "shows": "waits"} if master["shows"] == "review" else master for master in review["masters"]]
    assert next(exercise.together([{**review, "masters": waits}], files.policy(), fresh)).status == "does not work"
