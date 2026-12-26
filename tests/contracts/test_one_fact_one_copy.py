"""The context AutoOntology is given states each rule, term and question once (the context-audit skill)."""

import importlib.util
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("context_audit", ROOT / "skills/context-audit/scripts/context_audit.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def test_a_rule_stated_in_two_places_is_found():
    model = {"ai_context": {"instructions": "- Count each ward once"},
             "datasets": [{"ai_context": {"instructions": "- Beds are in wards\n  - count each ward  once"}}]}

    assert audit.findings([model]) == ["stated twice: count each ward once"]


def test_a_question_declared_twice_is_found():
    questions = [{"question": "How many wards are full?"}, {"question": "How many wards  are full?"}]

    assert audit.findings([], questions) == ["asked twice: how many wards are full?"]


def test_a_term_defined_twice_is_found_and_a_qualified_one_is_not():
    model = {"ai_context": {"instructions": "- A bed is a ward_id\n- A bed is a row\n- A day stay is a visit\n- A night stay is a date"}}

    assert audit.findings([model]) == ["defined twice, qualify each: bed"]


def test_the_declared_context_holds_each_rule_term_and_question_once():
    models = [yaml.safe_load(path.read_text()) for path in ROOT.glob("arks/*/destination/ontology/semantic-views.*.yaml")]

    questions = [each for path in ROOT.glob("arks/*/destination/ontology/questions.*.yaml")
                 for each in yaml.safe_load(path.read_text())["ontology_questions"]]

    assert models and questions
    assert audit.findings(models, questions) == []


def metric(name, sql, table="stay"):
    declared = {"name": name, "description": "Add across wards.", "expression": {"sql": sql}}
    return {"source": {"kind": "table", "identifier": ["silver", table]}, "metrics": [declared]}


def test_a_metric_named_twice_or_a_formula_declared_twice_is_found():
    model = {"datasets": [metric("nights", "SUM(nights)"), metric("nights", "COUNT(*)", "visit"), metric("total nights", "SUM( nights )")]}
    assert audit.findings([model]) == ["metric named twice: nights", "one formula under two names: nights, total nights"]


def test_a_rule_that_repeats_a_metrics_formula_is_found():
    model = {"ai_context": {"instructions": "- Stay length: SUM(nights) - SUM(leave)"}, "datasets": [metric("nights slept", "SUM(nights) - SUM(leave)")]}
    assert audit.findings([model]) == ["a rule repeats the formula of the metric: nights slept"]


def test_a_ratio_or_median_whose_description_allows_adding_it_is_found():
    def metric_of(name, sql, description):
        return {"source": {"kind": "table", "identifier": ["silver", name]}, "metrics": [{"name": name, "description": description, "expression": {"sql": sql}}]}

    model = {"datasets": [metric_of("night share", "SUM(nights) / NULLIF(SUM(beds), 0)", "Nights for each bed."),
                          metric_of("middle stay", "PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY nights)", "The middle stay."),
                          metric_of("stay share", "SUM(nights) / SUM(days)", "Never add or average it."),
                          metric_of("planned nights", "SUM(nights) FILTER (WHERE kind = 'planned/booked')", "Add across wards.")]}
    assert audit.findings([model]) == ["a ratio or median that does not say it is never added: night share",
                                       "a ratio or median that does not say it is never added: middle stay"]


def test_a_metric_that_does_not_say_how_it_adds_up_is_found():
    def metric_of(name, description):
        return {"source": {"kind": "table", "identifier": ["silver", name]},
                "metrics": [{"name": name, "description": description, "expression": {"sql": f"SUM({name})"}}]}

    model = {"datasets": [metric_of("beds held", "Beds at a date."), metric_of("beds free", "Add across wards, never across dates."),
                          metric_of("nights", "Adds across wards and periods."), metric_of("stays", "Never add it across groups.")]}
    assert audit.findings([model]) == ["a metric that does not say how it adds up: beds held"]
