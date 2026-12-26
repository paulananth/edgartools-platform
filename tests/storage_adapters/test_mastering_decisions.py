"""Step 6 of mastering under the real rules, with invented records: every judgement is recorded as a
decision (the rule and its version, the policy, the source record used and the golden record): a name match, a creation
by an exact name, a merge, a steward's resolution. A join by an identifier is no judgement and writes none (operator,
2026-11-10); the record's `bound_id` and the golden record's winners explain it."""

import copy
import json

from bezalel.mastering import merge
from bezalel.mdm import adapters
from bezalel.mdm.evidence import assertion
from tests.storage_adapters.test_mastering import AS_OF, POLICY, SEC, joined, live, opened

FORM4 = "sec.ownership.security.v2"
# The real policy creates nothing by a name; the decision of such a creation is shown under an invented rule.
NAMED = {"rule_id": "invented-issuer-symbol", "version": "1", "family": "exact_name_binding", "source": FORM4,
         "holder_sources": [], "applies_to_verdict": "security", "emits": ["bind"], "key": "issuer_symbol_id@1",
         "cross_reference": "issuer_symbol_id", "on_no_match": "mint", "on_several": "review"}


def naming_settings() -> merge.Settings:
    policy = copy.deepcopy(POLICY)
    policy["kinds"]["security"]["rules"].append(NAMED)
    policy["automatic_rules"].append({"kind": "security", "family": NAMED["family"], "rule_id": NAMED["rule_id"],
                                      "rule_version": NAMED["version"], "verdict": "bind"})
    return merge.Settings(policy, "invented-digest", "security", AS_OF)


SECURITY = naming_settings()


def binds(db):
    return [json.loads(b) for (b,) in db.rows("select body from match_decision where operation='bind'")]


def form4(key, issuer="1234567", symbol="EXZ"):
    return assertion(source_code=FORM4, record_key=key, publication_key="invented", revision=1, effective_at=None,
                     kind="security", fields={"name_of_issuer": "Example Corp"},
                     cross_references={"ticker": symbol, "issuer_symbol_id": adapters.FORMATS["issuer_symbol_id@1"](
                         {"issuer_cik": issuer, "symbol": symbol})})


def test_a_name_match_is_recorded_with_what_it_used_and_an_identifier_join_is_not(database_factory):
    with opened(database_factory) as db:
        holder, candidate = joined(db)
        (golden_id, golden), = live(db).items()
        (decision,) = binds(db)  # the name rule's, and only it: the CIK rule's join writes none
        assert decision["subject"] == candidate["subject"] and decision["rule_id"].startswith("sec-gleif-name")
        assert decision["entity_id"] == golden_id and decision["evidence"] == [candidate["assertion_id"]]
        assert decision["rule_version"] and decision["policy_digest"] == "invented-digest"
        # Both records are on the golden record all the same: where each went is its own `bound_id`.
        assert sorted(golden["subjects"]) == sorted([holder["subject"], candidate["subject"]])


def test_a_creation_by_a_name_rule_is_recorded_and_a_replay_writes_nothing_twice(database_factory):
    with opened(database_factory) as db:
        first, second = form4("one"), form4("two")  # the same issuer and symbol: one Security is created, the second joins
        merge.merge_file(db, SECURITY, [first, second])
        (golden_id, _), = live(db).items()
        made = binds(db)
        assert {d["subject"] for d in made} == {first["subject"], second["subject"]}
        assert {d["rule_id"] for d in made} == {NAMED["rule_id"]} and {d["entity_id"] for d in made} == {golden_id}
        merge.merge_file(db, SECURITY, [first, second], again=True)
        assert len(binds(db)) == 2


def test_a_surviving_value_traces_to_the_source_record_that_supplied_it(database_factory):
    with opened(database_factory) as db:
        holder, candidate = joined(db)
        (golden_id, golden), = live(db).items()
        winner = golden["fields"]["name"]["winner"]
        assert winner["assertion_id"] == holder["assertion_id"]
        assert (winner["source_code"], winner["record_key"]) == ("sec.company.v1", holder["record_key"])


def test_every_bound_record_is_explained_and_one_moved_by_hand_is_not(database_factory):
    from bezalel.mastering import reads

    with opened(database_factory) as db:
        joined(db)  # a creation, and a name match with its decision
        merge.merge_file(db, SECURITY, [form4("one"), form4("two")])  # a creation, and a join by the same name rule
        found = reads.explained(db)

        assert found["unexplained"] == 0 and found["unexplained_by_source"] == {}
        assert found["records_bound"] == found["by_decision"] + found["created"] + found["by_identifier"] == 4

        # A record moved by hand to another golden record, with no decision and no identifier in common, is unexplained.
        stray = next(s for (s,) in db.rows("select subject from source_record where source_code=%s", [SEC]))
        other = next(e for (e,) in db.rows("select distinct entity_id from source_record where source_code=%s", [FORM4]))
        db.cursor.execute("update source_record set entity_id=%s where subject=%s", [other, stray])
        db.commit()
        moved = reads.explained(db)

        assert moved["unexplained"] >= 1 and SEC in moved["unexplained_by_source"]


def test_a_file_of_only_set_aside_records_is_merged_with_nothing_released(database_factory):
    """A bundle whose every document is set aside (not a listed operating company) has no kind: the merge records the
    set-aside records and the file is done. It raised KeyError('') on the empty kind (hosted SEC company load)."""
    from bezalel.mastering import merge as merge_module
    from tests.storage_adapters.test_mastering import AS_OF, POLICY, SEC

    aside = {"deferred_id": "d1", "source_code": SEC, "reason": "not_listed_operating", "record_locator": "x:1"}
    with opened(database_factory) as db:
        done = merge_module.merge_file(db, merge_module.Settings(POLICY, "invented-digest", "", AS_OF), [],
                                       deferred=[aside], quiet={})

        assert done["skipped"] is False and done["released"] == 0 and done["records"] == 0
        assert db.rows("select count(*) from deferred_record") == [(1,)]
