"""The context AutoOntology is given holds each fact once and states each rule once (the context-audit skill)."""

import importlib.util
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("context_audit", ROOT / "skills/context-audit/scripts/context_audit.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def test_a_view_that_repeats_a_table_the_reader_reads_is_found():
    sources = [{"latest": {"silver.visit_latest": {"of": "silver.visit"}}}]

    assert audit.findings(sources, []) == ["silver.visit_latest repeats silver.visit: one fact, one copy"]


def test_a_view_that_stands_in_for_a_table_the_reader_does_not_read_is_no_copy():
    sources = [{"withheld": {"silver.slip": ["patient_note"]}}]

    assert audit.findings(sources, []) == []


def test_a_rule_stated_in_two_places_is_found():
    model = {"ai_context": {"instructions": "- Count each ward once"},
             "datasets": [{"ai_context": {"instructions": "- Beds are in wards\n  - count each ward  once"}}]}

    assert audit.findings([], [model]) == ["stated twice: count each ward once"]


def test_a_question_declared_twice_is_found():
    questions = [{"question": "How many wards are full?"}, {"question": "How many wards  are full?"}]

    assert audit.findings([], [], questions) == ["asked twice: how many wards are full?"]


def test_a_term_defined_twice_is_found_and_a_qualified_one_is_not():
    model = {"ai_context": {"instructions": "- A bed is a ward_id\n- A bed is a row\n- A day stay is a visit\n- A night stay is a date"}}

    assert audit.findings([], [model]) == ["defined twice, qualify each: bed"]


def test_the_declared_context_holds_each_fact_and_rule_once():
    sources = audit.sources_of(ROOT / "infra/catalog-sources.json")
    models = [yaml.safe_load(path.read_text()) for path in ROOT.glob("arks/*/destination/ontology/semantic-views.*.yaml")]

    questions = [each for path in ROOT.glob("arks/*/destination/ontology/questions.*.yaml")
                 for each in yaml.safe_load(path.read_text())["ontology_questions"]]

    assert models and questions
    assert audit.findings(sources, models, questions) == []
