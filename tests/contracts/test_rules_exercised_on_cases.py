"""Every rule that needs no store gives its invented cases' written answers, and the exerciser names one that does not."""

import copy
import importlib.util
from pathlib import Path

import pytest

from bezalel.rules import files

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "tests/fixtures/rule-cases/finance.yaml"
_spec = importlib.util.spec_from_file_location("exercise_rules", ROOT / "skills/exercise-rules/scripts/exercise_rules.py")
exercise = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exercise)


def test_every_rule_that_needs_no_store_works(capsys):
    assert exercise.main(["--cases", str(CASES)]) == 0, capsys.readouterr().out


@pytest.mark.parametrize("family, run, change, rule, status", [
    ("identifiers", exercise.identifiers, lambda c: c.pop("lei"), "lei", "no case"),
    ("identifiers", exercise.identifiers, lambda c: c["lei"].update(refused=[["ZZZZ00INVENTED000156", "invalid_lei"]]), "lei", "does not work"),
    ("silver", exercise.silver_checks, lambda c: c["window_years_known"].pop("fails"), "company_measure window_years_known", "no case"),
    ("silver", exercise.silver_checks, lambda c: c["window_years_known"].update(passes=[2]), "company_measure window_years_known", "does not work"),
])
def test_a_rule_with_no_case_or_another_answer_is_named(family, run, change, rule, status):
    cases = copy.deepcopy(files.load(CASES)[family])
    change(cases)
    assert [(each.rule, each.status) for each in run(cases) if each.status != "works"] == [(rule, status)]
