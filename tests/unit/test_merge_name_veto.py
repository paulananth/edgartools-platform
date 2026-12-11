"""The Merge Stage's one-identifier veto reads the pair comparison's namespace (invented values)."""
from __future__ import annotations

from collections import Counter, defaultdict

from edgar_warehouse.mastering import merge
from edgar_warehouse.mdm import matching

NAMESPACE = "invented_reference"
RULE = {"rule_id": "invented-pair", "version": "v1", "source": "right-source", "holder_source": "left-source",
        "when": [{"primitive": "waterfall_pass@1", "args": {}}, {"primitive": "holds_no_other_identifier@1", "args": {}}]}


class Store:
    """Holds each golden record's identifiers and the pairs the Name Matching proposed."""

    def __init__(self, held: dict, pairs: list):
        self.held, self.pairs, self.added = held, pairs, []

    def name_pairs(self, *_):
        import json
        return [(json.dumps(right), json.dumps(left)) for right, left in self.pairs]

    def bound(self, subjects):
        return {s: f"entity-of-{s}" for s in subjects if s.startswith("left")}

    def lock_masters(self, _):
        pass

    def identifiers_of(self, entities, namespaces):
        found = defaultdict(lambda: defaultdict(set))
        for entity in entities:
            for namespace in namespaces:
                found[entity][namespace] |= self.held.get(entity, {}).get(namespace, set())
        return found

    def add_identifiers(self, rows):
        self.added += rows


def run(monkeypatch, rule, held):
    def right(n, value):
        return {"subject": f"right-{n}", "assertion_id": f"a-{n}", "source_code": "right-source",
                "identifiers": {NAMESPACE: value}}
    left = [{"subject": f"left-{n}", "source_code": "left-source"} for n in (1, 2)]
    pairs = [(right(1, "R1"), left[0]), (right(2, "R2"), left[1])]
    monkeypatch.setattr(merge, "_rules", lambda settings: [rule])
    monkeypatch.setattr(merge, "current_record_views", lambda sides, as_of: {s["subject"]: s for s in sides})
    monkeypatch.setattr(matching, "comparison_profile", lambda r: {"identifier_namespace": NAMESPACE})
    monkeypatch.setattr(matching, "compare_candidate_records", lambda r, found: [[True, False] for _ in found])
    store = Store(held, pairs)
    settings = merge.Settings(policy={}, policy_digest="d", kind="invented", as_of="2026-01-01T00:00:00Z")
    named = merge._match_names(store, settings, left, {}, Counter(), binds := [])
    return named, store.added, [b["reason"] for b in binds]


def test_a_master_holding_another_identifier_of_the_namespace_gains_no_pair(monkeypatch):
    held = {"entity-of-left-1": {NAMESPACE: {"R1"}}, "entity-of-left-2": {NAMESPACE: {"OTHER"}, "lei": {"R2"}}}
    named, added, reasons = run(monkeypatch, RULE, held)
    assert named == {"right-1": "entity-of-left-1"}
    assert added == [(NAMESPACE, "R1", "entity-of-left-1")]
    assert reasons == [f"name_match {NAMESPACE}"]


def test_without_the_veto_every_pair_binds(monkeypatch):
    rule = {**RULE, "when": RULE["when"][:1]}
    held = {"entity-of-left-2": {NAMESPACE: {"OTHER"}}}
    named, added, _ = run(monkeypatch, rule, held)
    assert named == {"right-1": "entity-of-left-1", "right-2": "entity-of-left-2"}
    assert sorted(added) == [(NAMESPACE, "R1", "entity-of-left-1"), (NAMESPACE, "R2", "entity-of-left-2")]


def test_two_name_rules_joining_one_source_by_different_identifiers_are_refused(monkeypatch):
    """The Stage keeps one matched value a record, so one source is name-matched by one identifier."""
    import pytest

    rules = [{**RULE, "rule_id": "first", "pair_comparison": "a"}, {**RULE, "rule_id": "second", "pair_comparison": "b"}]
    monkeypatch.setattr(merge, "_rules", lambda settings: rules)
    monkeypatch.setattr(matching, "comparison_profile", lambda r: {"identifier_namespace": f"namespace-{r['pair_comparison']}"})
    settings = merge.Settings(policy={}, policy_digest="d", kind="invented", as_of="2026-01-01T00:00:00Z")
    with pytest.raises(ValueError, match="right-source.*namespace-a.*namespace-b"):
        merge._name_matched_namespaces(settings)
    monkeypatch.setattr(matching, "comparison_profile", lambda r: {"identifier_namespace": NAMESPACE})
    assert merge._name_matched_namespaces(settings) == {"right-source": NAMESPACE}
