"""Engine vocabulary is configuration; new kinds need no entity-name branch."""
import copy
import json
import os
import subprocess
import shutil
import sys

import pytest

from edgar_warehouse.mdm import catalog, execution
from edgar_warehouse.rules import files
from tests.support.kinds import write_catalog


def write(root, body):
    write_catalog(root, body)


def test_each_kind_holding_golden_records_has_one_rules_file_and_back():
    """The kinds are RDM code set mdm-kinds; a code that holds golden records has its merge rules file."""
    codes = files.kinds()
    assert sorted(catalog.CATALOG["kinds"]) == sorted(code["code"] for code in codes)
    golden = {code["code"] for code in codes if code["properties"]["golden_records"]}
    assert golden == {path.stem for path in (files.ROOT / "merge" / "kinds").glob("*.yaml")}
    assert all(code["label"].strip() and code["definition"].strip() for code in codes)


def test_every_probable_kind_a_rule_names_is_a_kind():
    """A held-back record's probable kind is a code of mdm-kinds, with or without golden records."""
    named = {step["probable_kind"] for kind in files.policy()["kinds"].values()
             for rule in kind.get("rules", []) for step in rule.get("steps", [])
             if step.get("probable_kind")}
    assert named and named <= set(catalog.CATALOG["kinds"])


def test_a_catalog_that_lists_its_kinds_is_refused(tmp_path):
    (tmp_path / catalog.RELATIVE).parent.mkdir(parents=True)
    (tmp_path / catalog.RELATIVE).write_text(files.dumps({**catalog.CATALOG, "kinds": ["company"]}))
    with pytest.raises(ValueError, match="pins its kinds as an RDM code set"):
        catalog.load(tmp_path)


def test_configuration_is_part_of_the_execution_identity():
    """The core's settings and each ark's part are pinned with the code a run executes."""
    assert [path.name for path in catalog.paths()] == ["engine-v1.yaml", "engine-v1.finance.yaml"]
    assert set(catalog.paths()) <= set(execution.runtime_files())


def test_a_core_with_no_ark_names_no_kind_or_comparison(tmp_path):
    """The core gives only the version; a section no ark gives is empty, and no kind is pinned."""
    (tmp_path / catalog.RELATIVE).parent.mkdir(parents=True)
    (tmp_path / catalog.RELATIVE).write_text("version: invented-engine-v1\n")
    assert catalog.load(tmp_path) == {
        "version": "invented-engine-v1", "kinds": [], "profiles": {}, "reference_tables": {},
        "default_jurisdiction_table": None, "pair_comparisons": {}, "default_pair_comparison": None,
        "pair_passes": None}
    assert files.kinds(tmp_path) == []


def test_an_ark_part_gives_its_sections(tmp_path):
    """An ark's part beside the core's file adds its kinds and profiles; a default with no table it names is refused."""
    write(tmp_path, {"version": "invented-engine-v1", "kinds": ["invented-kind"]})
    core = files.load(tmp_path / catalog.RELATIVE)
    (tmp_path / catalog.RELATIVE).write_text(files.dumps({"version": core["version"]}))
    part = tmp_path / "mastering" / "engine-v1.invented.yaml"
    part.write_text(files.dumps({"kinds": core["kinds"], "profiles": {"invented-role": ["invented-kind"]}}))
    loaded = catalog.load(tmp_path)
    assert (loaded["kinds"], loaded["profiles"]) == (["invented-kind"], {"invented-role": ["invented-kind"]})
    part.write_text(files.dumps({"kinds": core["kinds"], "default_jurisdiction_table": "absent"}))
    with pytest.raises(ValueError, match="reference tables"):
        catalog.load(tmp_path)


def test_mastering_runs_its_checks_with_no_ark(tmp_path):
    """With the finance ark's engine settings removed, mastering imports, finds no waterfall and checks a policy."""
    shutil.copytree(files.ROOT, tmp_path / "rules")
    shutil.copytree(files.sources_root(), tmp_path / "sources")
    (tmp_path / "rules" / "mastering" / "engine-v1.finance.yaml").unlink()
    program = '''
from edgar_warehouse.mdm import catalog, execution
from edgar_warehouse.mdm.activation import check_policy
from edgar_warehouse.mdm.evidence import KINDS
from edgar_warehouse.mdm.names import REFERENCE_TABLES, reference_code
from edgar_warehouse.mdm.waterfall_passes import spec
assert (KINDS, REFERENCE_TABLES, catalog.CATALOG["pair_comparisons"]) == (frozenset(), {}, {})
assert reference_code("invented") is None
assert spec({"kinds": {}}) == {"passes": []}
check_policy({"kinds": {}})
assert [path.name for path in catalog.paths()] == ["engine-v1.yaml"]
'''
    result = subprocess.run([sys.executable, "-c", program],
                            env={**os.environ, "EDGAR_RULES_ROOT": str(tmp_path / "rules")},
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("change", ["valid", "missing_version", "empty_fields", "duplicate_fields",
                                    "bad_field", "bad_weight", "boolean_weight", "unknown"])
def test_master_search_is_configured_and_validated(tmp_path, change):
    body = copy.deepcopy(catalog.CATALOG)
    spec = {"version": "invented-search-v1", "name_fields": ["invented_name", "invented_fallback"],
            "position_weight": 0.1}
    body["master_search"] = spec
    if change == "missing_version": spec.pop("version")
    elif change == "empty_fields": spec["name_fields"] = []
    elif change == "duplicate_fields": spec["name_fields"] *= 2
    elif change == "bad_field": spec["name_fields"] = [1]
    elif change == "bad_weight": spec["position_weight"] = 0
    elif change == "boolean_weight": spec["position_weight"] = True
    elif change == "unknown": spec["invented"] = True
    write(tmp_path, body)
    if change == "valid":
        assert catalog.load(tmp_path)["master_search"] == spec
    else:
        with pytest.raises(ValueError, match="Master search"):
            catalog.load(tmp_path)


@pytest.mark.parametrize("change", ["valid", "missing_version", "unknown_kind", "no_keys", "empty_key",
                                    "duplicate_fields", "bad_field", "unknown"])
def test_detail_lookups_are_configured_and_validated(tmp_path, change):
    body = copy.deepcopy(catalog.CATALOG)
    body["kinds"].append("invented-kind")
    spec = {"version": "invented-lookup-v1", "kind": "invented-kind", "detail": "invented_rows",
            "keys": {"venue": ["invented_venue", "invented_symbol"]}}
    body["detail_lookups"] = spec
    if change == "missing_version": spec.pop("version")
    elif change == "unknown_kind": spec["kind"] = "invented-absent-kind"
    elif change == "no_keys": spec["keys"] = {}
    elif change == "empty_key": spec["keys"]["venue"] = []
    elif change == "duplicate_fields": spec["keys"]["venue"] *= 2
    elif change == "bad_field": spec["keys"]["venue"] = [1]
    elif change == "unknown": spec["invented"] = True
    write(tmp_path, body)
    if change == "valid":
        assert catalog.load(tmp_path)["detail_lookups"] == spec
    else:
        with pytest.raises(ValueError, match="Detail lookups"):
            catalog.load(tmp_path)


def test_invented_kind_and_profile_are_loaded_without_engine_edits(tmp_path):
    body = copy.deepcopy(catalog.CATALOG)
    body["kinds"].append("invented-kind")
    body["profiles"]["invented-profile"] = ["invented-kind"]
    shutil.copytree(files.ROOT, tmp_path, dirs_exist_ok=True)
    write(tmp_path, body)
    assert catalog.load(tmp_path) == body
    program = '''
from edgar_warehouse.mdm.evidence import KINDS, PROFILE_KINDS, assertion, validate_assertion
assert "invented-kind" in KINDS
assert PROFILE_KINDS["invented-profile"] == {"invented-kind"}
body = assertion(source_code="invented-source", record_key="invented-key", publication_key="invented-delivery",
                 revision=1, effective_at=None, kind="invented-kind", fields={})
validate_assertion(body)
'''
    result = subprocess.run([sys.executable, "-c", program], env={**os.environ, "EDGAR_RULES_ROOT": str(tmp_path)},
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("change", ["duplicate_kind", "unknown_profile_kind"])
def test_invalid_catalog_is_refused(tmp_path, change):
    body = copy.deepcopy(catalog.CATALOG)
    if change == "duplicate_kind": body["kinds"].append(body["kinds"][0])
    else: body["profiles"]["invented"] = ["absent-kind"]
    write(tmp_path, body)
    with pytest.raises(ValueError): catalog.load(tmp_path)


@pytest.mark.parametrize("initial", ["selected", "fallback", "ark part"])
def test_same_process_catalog_drift_is_refused_before_execution_identity(tmp_path, initial):
    shutil.copytree(files.ROOT, tmp_path, dirs_exist_ok=True)
    if initial == "fallback": (tmp_path / catalog.RELATIVE).unlink()
    changed = "engine-v1.finance.yaml" if initial == "ark part" else "engine-v1.yaml"
    program = f'''
from edgar_warehouse.mdm import catalog, execution
from edgar_warehouse.mdm.activation import check_policy
from edgar_warehouse.rules import files
assert {{path: path.read_bytes() for path in catalog.paths()}} == catalog.LOADED
selected = files.ROOT / "mastering" / "{changed}"
selected.parent.mkdir(parents=True, exist_ok=True)
selected.write_text((selected.read_text() if selected.exists() else "") + "\\n# invented changed catalog\\n")
for action in (execution.runtime_files, lambda: check_policy({{"kinds": {{}}}})):
    try:
        action()
    except ValueError as error:
        assert "catalog changed after loading" in str(error)
    else:
        raise AssertionError("A changed catalog was fingerprinted or executed")
'''
    result = subprocess.run([sys.executable, "-c", program], env={**os.environ, "EDGAR_RULES_ROOT": str(tmp_path)},
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("change", ["unknown_default", "unknown_selector", "blank_pin"])
def test_invalid_reference_selector_is_refused(tmp_path, change):
    body = copy.deepcopy(catalog.CATALOG)
    alias = body["default_jurisdiction_table"]
    if change == "unknown_default": body["default_jurisdiction_table"] = "absent"
    elif change == "unknown_selector": body["reference_tables"][alias]["sql"] = "forbidden"
    else: body["reference_tables"][alias]["pin"] = " "
    write(tmp_path, body)
    with pytest.raises(ValueError, match="reference tables"):
        catalog.load(tmp_path)


def test_invented_reference_selector_reaches_normal_matching_caller(tmp_path):
    import hashlib

    shutil.copytree(files.ROOT, tmp_path, dirs_exist_ok=True)
    rows = [{"code": "SYNTHETIC", "crosswalk": [
        ["invented-target", "one", "ZZ-Q", "exact"],
        ["ignored-target", "one", "ignored", "exact"],
        ["invented-target", "one", "ignored", "approximate"]]}]
    raw = (json.dumps(rows[0]) + "\n").encode()
    relative = tmp_path / "reference/published/invented-codes/one/canonical.jsonl"
    relative.parent.mkdir(parents=True)
    relative.write_bytes(raw)
    pins_path = tmp_path / "merge/reference-pins.invented.yaml"
    pins = {}
    pins["invented-pin"] = {"code_set": "invented-codes", "version": "one",
                            "sha256": hashlib.sha256(raw).hexdigest()}
    pins_path.write_text(files.dumps(pins))
    body = copy.deepcopy(catalog.CATALOG)
    body["reference_tables"] = {"invented-alias": {
        "pin": "invented-pin", "target_set": "invented-target", "match_type": "exact"}}
    body["default_jurisdiction_table"] = "invented-alias"
    for pair in body["pair_comparisons"].values():
        pair["left_jurisdiction_table"] = "invented-alias"
    write(tmp_path, body)
    program = '''
from edgar_warehouse.mdm.names import REFERENCE_TABLES, reference_code
from edgar_warehouse.mdm.matching import compare_candidate_records
assert REFERENCE_TABLES == {"invented-alias": {"SYNTHETIC": "ZZ-Q"}}
assert reference_code("synthetic") == "ZZ-Q"
'''
    result = subprocess.run([sys.executable, "-c", program],
        env={**os.environ, "EDGAR_RULES_ROOT": str(tmp_path)}, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("reverse", [False, True])
def test_configured_crosswalk_refuses_ambiguous_targets_in_either_order(monkeypatch, reverse):
    from edgar_warehouse.mdm.names import load_reference_tables

    crosswalk = [["invented-target", "one", "ZZ-Q", "exact"],
                 ["invented-target", "two", "YY-Q", "exact"]]
    if reverse: crosswalk.reverse()
    monkeypatch.setattr(files, "pinned_reference", lambda pin: [{"code": "synthetic", "crosswalk": crosswalk}])
    selectors = {"invented-alias": {"pin": "invented-pin", "target_set": "invented-target", "match_type": "exact"}}
    with pytest.raises(ValueError, match="Ambiguous configured reference crosswalk"):
        load_reference_tables(selectors)
    crosswalk[1][2] = crosswalk[0][2]
    assert load_reference_tables(selectors) == {"invented-alias": {"synthetic": crosswalk[0][2]}}
