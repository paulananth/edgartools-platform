"""A source's processing identity holds only what its files are read and merged under."""

from edgar_warehouse.mdm import changed_files

PINS = {"place-codes": {"code_set": "place-codes", "version": "1", "sha256": "a" * 64},
        "link-types": {"code_set": "link-types", "version": "3", "sha256": "b" * 64}}
POLICY = {"reference_pins": PINS, "kinds": {}}
CATALOG = {"version": "engine-v1", "reference_tables": {"places": {"pin": "place-codes"}}}
RULES = {"source.yaml": {"read": {"checks": [{"check": "in_lookup", "table": "link-types"}]}}}


def _names(inputs):
    return {entry["name"]: entry["sha256"] for entry in inputs}


def test_a_pin_joins_where_the_sources_rules_or_the_catalog_name_it():
    assert _names(changed_files.read_inputs(RULES, POLICY, CATALOG)).keys() == {
        "catalog", "pin:place-codes", "pin:link-types"}
    alone = _names(changed_files.read_inputs({"source.yaml": {}}, POLICY, CATALOG))
    assert alone.keys() == {"catalog", "pin:place-codes"}  # named by the catalog only
    assert alone["pin:place-codes"] == "a" * 64


def test_a_pin_no_one_names_moves_no_identity():
    before = changed_files.identity(RULES, "s" * 64, changed_files.read_inputs(RULES, POLICY, CATALOG))
    moved = {**PINS, "unread": {"code_set": "unread", "version": "1", "sha256": "c" * 64}}
    after = changed_files.identity(RULES, "s" * 64,
                                   changed_files.read_inputs(RULES, {**POLICY, "reference_pins": moved}, CATALOG))
    assert after == before


def test_a_named_pin_or_the_catalog_moves_the_identity():
    def identity(policy, catalog):
        return changed_files.identity(RULES, "s" * 64, changed_files.read_inputs(RULES, policy, catalog))

    before = identity(POLICY, CATALOG)
    repinned = {**PINS, "link-types": {**PINS["link-types"], "version": "4", "sha256": "d" * 64}}
    assert identity({**POLICY, "reference_pins": repinned}, CATALOG) != before
    assert identity(POLICY, {**CATALOG, "version": "engine-v2"}) != before


def test_a_merge_batch_is_keyed_by_the_processing_identity_its_files_were_read_under():
    from edgar_warehouse.workers.mastering_merge import _identity

    spec = {"source_code": "fixture.rows", "publication": {"publication_key": "p", "revision": 1}}
    known = {"fixture.rows": 3}  # the source's reading, already looked up

    def key(policy, processing):
        return _identity(None, {"policy_digest": policy, "processing": processing}, spec, known)

    assert key("a" * 64, "p" * 64) == key("b" * 64, "p" * 64)  # another source's rule moved the whole policy
    assert key("a" * 64, "p" * 64) != key("a" * 64, "q" * 64)


def test_a_merge_manifest_without_a_processing_identity_is_refused():
    import pytest

    from edgar_warehouse.workers.mastering_merge import _identity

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
