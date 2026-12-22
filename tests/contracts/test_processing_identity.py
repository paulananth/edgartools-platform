"""The shared inputs of a processing identity, and the merge batches it keys."""

from bezalel.mdm import changed_files

PINS = {"place-codes": {"code_set": "place-codes", "version": "1", "sha256": "a" * 64},
        "link-types": {"code_set": "link-types", "version": "3", "sha256": "b" * 64}}
POLICY = {"reference_pins": PINS, "kinds": {}}
CATALOG = {"version": "engine-v1", "reference_tables": {"places": {"pin": "place-codes"}}}
RULES = {"source.yaml": {"read": {"dq_checks": [{"check": "in_lookup", "table": "link-types"}]}}}


def _names(inputs):
    return {entry["name"]: entry["sha256"] for entry in inputs}


def _inputs(rules=RULES, pins=PINS, catalog=CATALOG):
    return changed_files.read_inputs(rules, {"reference_pins": pins, "kinds": {}}, catalog, "fixture.rows")


def test_a_pin_joins_where_the_targets_rules_or_the_engine_settings_name_it():
    assert _names(_inputs()).keys() == {"catalog", "pin:place-codes", "pin:link-types"}
    alone = _names(_inputs(rules={"source.yaml": {}}))
    assert alone.keys() == {"catalog", "pin:place-codes"}  # named by the settings only
    assert alone["pin:place-codes"] == "a" * 64


def test_a_target_that_merges_nothing_holds_only_the_pins_its_own_rules_name():
    assert _names(changed_files.read_inputs(RULES, POLICY, CATALOG)).keys() == {"pin:link-types"}


def test_a_pin_no_one_names_moves_no_identity():
    moved = {**PINS, "unread": {"code_set": "unread", "version": "1", "sha256": "c" * 64}}
    assert _inputs(pins=moved) == _inputs()


def test_a_named_pin_or_an_engine_setting_moves_the_identity():
    def identity(**changed):
        return changed_files.identity(RULES, "s" * 64, _inputs(**changed))

    repinned = {**PINS, "link-types": {**PINS["link-types"], "version": "4", "sha256": "d" * 64}}
    assert identity(pins=repinned) != identity()
    assert identity(catalog={**CATALOG, "profiles": {"adviser": ["person"]}}) != identity()


def test_a_merge_batch_is_keyed_by_the_processing_identity_its_files_were_read_under():
    from bezalel.workers.mastering_merge import _identity

    spec = {"source_code": "fixture.rows", "publication": {"publication_key": "p", "revision": 1}}
    known = {"fixture.rows": 3}  # the source's reading, already looked up

    def key(policy, processing):
        return _identity(None, {"policy_digest": policy, "processing": processing}, spec, known)

    assert key("a" * 64, "p" * 64) == key("b" * 64, "p" * 64)  # another source's rule moved the whole policy
    assert key("a" * 64, "p" * 64) != key("a" * 64, "q" * 64)


def test_a_merge_manifest_without_a_processing_identity_is_refused():
    import pytest

    from bezalel.workers.mastering_merge import _identity

    spec = {"source_code": "fixture.rows", "publication": {"publication_key": "p", "revision": 1}}
    with pytest.raises(ValueError, match="prepare its batches again"):
        _identity(None, {"policy_digest": "a" * 64}, spec, {"fixture.rows": 3})


def test_a_pin_named_by_its_code_set_or_in_the_kind_the_source_matches_in_joins():
    pins = {"places": {"code_set": "place-codes", "version": "1", "sha256": "a" * 64},
            "forms": {"code_set": "legal-forms", "version": "1", "sha256": "b" * 64}}
    policy = {"reference_pins": pins, "kinds": {
        "company": {"lists": {"forms": "legal-forms"}, "rules": [{"rule_id": "r", "source": "fixture.rows"}]},
        "fund": {"lists": {"other": "unread"}, "rules": [{"rule_id": "s", "source": "fixture.other"}]}}}
    rules = {"source.yaml": {"read": {"lookup": "place-codes"}}}
    assert _names(changed_files.read_inputs(rules, policy, {}, "fixture.rows")).keys() == {
        "catalog", "pin:places", "pin:forms"}
    assert _names(changed_files.read_inputs({}, policy, {}, "fixture.other")).keys() == {"catalog"}


def test_a_pin_or_type_only_another_sources_rule_of_the_kind_names_does_not_join():
    policy = {"reference_pins": {"forms": {"code_set": "legal-forms", "version": "1", "sha256": "b" * 64}}, "kinds": {
        "company": {"identifiers": {"plate": {"sources": ["fixture.other"], "normalizer": "plate"}}, "rules": [
            {"rule_id": "r", "source": "fixture.rows"},
            {"rule_id": "s", "source": "fixture.other", "when": [
                {"args": {"namespace": "plate", "table": "legal-forms"}}]}]}}}
    types = {"plate": {"identifier": "plate", "version": 1}}
    assert _names(changed_files.read_inputs({}, policy, {}, "fixture.rows", types=types)).keys() == {"catalog"}
    assert _names(changed_files.read_inputs({}, policy, {}, "fixture.other", types=types)).keys() == {
        "catalog", "pin:forms", "identifier:plate"}
