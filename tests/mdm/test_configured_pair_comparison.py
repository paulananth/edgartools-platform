"""Invented record vocabulary reaches the normal native comparison facade."""

import copy
import os
import shutil
import subprocess
import sys

import pytest

from edgar_warehouse.mdm import catalog
from edgar_warehouse.rules import files
from tests.support.kinds import write_catalog


@pytest.fixture
def configured_root(tmp_path):
    shutil.copytree(files.ROOT, tmp_path, dirs_exist_ok=True)
    body = copy.deepcopy(catalog.CATALOG)
    body["kinds"].append("invented-kind")
    body["default_pair_comparison"] = "invented-comparison"
    body["pair_comparisons"]["invented-comparison"] = {
        "name_field": "invented_name",
        "identifier_namespace": "invented_reference",
        "name_count_field": "invented_name_count",
        "waterfall_field": "invented_assignment",
        "waterfall_identifier_field": "invented_target",
        "eligibility_kind": "invented-kind",
        "eligibility_categories": ["INVENTED"],
        "status_field": "matching.invented_status",
        "registration_status_field": "invented_registration",
        "left_address_fields": ["invented_location"],
        "right_address_fields": ["invented_preferred", "invented_fallback"],
        "left_country_field": "matching.invented_country",
        "right_last_update_field": "invented_updated",
        "eligibility_test": "right_record_eligible@1",
        "name_count_reading": "invented/name-count.yaml",
        "waterfall_version": "invented-assignment-v1",
    }
    write_catalog(tmp_path, body)
    return tmp_path


PROGRAM = '''
import copy
from edgar_warehouse.mdm.matching import compare_candidate_records
PASSES_VERSION = "invented-assignment-v1"
from edgar_warehouse.mdm.store import Conflict

def field(value): return {"op": "value", "value": value}
place = {"street": "1 INVENTED WAY", "city": "EXAMPLE", "postcode": "11111", "country": "ZZ"}
entry = {"key": "INVENTED LAB INC", "invented_keys": ["origin-1"],
         "invented_key_count": 1, "invented_matches": [["target-1", "2026-01-01T00:00:00Z"]],
         "invented_match_count": 1, "invented_other_count": 0,
         "invented_assignment": {"version": PASSES_VERSION, "pass": "name and full address", "invented_target": "target-1",
             "last_update": "2026-01-01T00:00:00Z", "key": "INVENTED LAB INC", "flags": [], "via": "legal name"}}
left = {"record_key": "origin-1", "fields": {"invented_name": field("INVENTED LAB INC")},
        "provenance": {"matching": {"invented_name_count": entry, "invented_location": place}}}
right = {"kind": "invented-kind", "identifiers": {"invented_reference": "target-1"},
         "effective_at": "2026-01-01T00:00:00Z",
         "fields": {"invented_name": field("INVENTED LAB INC"), "invented_registration": field("ISSUED")},
         "provenance": {"matching": {"invented_status": "ACCEPTED", "invented_preferred": place}}}
names = {"left_normalizer": "normalize_text@legal-form-kept-v1", "right_normalizer": "normalize_text@legal-form-kept-v1"}
eligibility = {"categories": ["INVENTED"], "entity_statuses": ["ACCEPTED"],
               "refused_registration_statuses": ["REFUSED"]}
def compare(primitive, args):
    return compare_candidate_records({"when": [{"primitive": primitive, "args": args}]}, [(left, right)])
def eligible(): return compare("right_record_eligible@1", eligibility)
def waterfall_pass(): return compare("waterfall_pass@1", {**names, "pass": "name and full address", "compare": ["street", "city", "postcode"], "refused_flags": []})
def either(**changes):  # the shape of "name and city or postcode": the city or the postcode
    right["provenance"]["matching"]["invented_preferred"] = {**place, **changes}
    return compare("waterfall_pass@1", {**names, "pass": "name and full address", "compare": [["city", "postcode"]], "refused_flags": []})
'''


SCENARIOS = {
    "eligibility": 'assert eligible() == [[True, False]]',
    "eligibility_wrong_kind": 'right["kind"] = "other-kind"; assert eligible() == [[False, False]]',
    "eligibility_refused": 'right["fields"]["invented_registration"] = field("REFUSED"); assert eligible() == [[False, False]]',
    "eligibility_missing_status": 'del right["provenance"]["matching"]["invented_status"]; assert eligible() == [[False, False]]',
    "eligibility_withheld_status": 'right["provenance"]["quality"] = {"withheld": ["matching.invented_status"]}; assert eligible() == [[False, False]]',
    "waterfall_pass": 'assert waterfall_pass() == [[True, False]]',
    "waterfall_mismatch": 'right["provenance"]["matching"]["invented_preferred"] = {**place, "street": "2 ELSEWHERE"}; assert waterfall_pass() == [[False, False]]',
    "waterfall_fallback": 'del right["provenance"]["matching"]["invented_preferred"]; right["provenance"]["matching"]["invented_fallback"] = place; assert waterfall_pass() == [[True, False]]',
    "waterfall_either_city": 'assert either(postcode="99999") == [[True, False]]',
    "waterfall_either_postcode": 'assert either(city="ELSEWHERE") == [[True, False]]',
    "waterfall_either_neither": 'assert either(city="ELSEWHERE", postcode="99999") == [[False, False]]',
    "waterfall_either_country": 'assert either(country="YY") == [[False, False]]',
    "waterfall_stale_version": 'right["effective_at"] = "2026-02-01T00:00:00Z"; assert waterfall_pass() == [[False, False]]',
    "unknown_profile": '''
try:
    compare_candidate_records({"pair_comparison": "absent-profile", "when": []}, [(left, right)])
except Conflict:
    pass
else:
    raise AssertionError("Unknown comparison profile was accepted")
''',
}


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_configured_record_shape_reaches_normal_comparison(configured_root, scenario):
    result = subprocess.run(
        [sys.executable, "-c", PROGRAM + "\n" + SCENARIOS[scenario]],
        env={**os.environ, "EDGAR_RULES_ROOT": str(configured_root)},
        capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr


def test_rule_selects_another_profile_without_changing_the_default(configured_root):
    body = files.load(configured_root / catalog.RELATIVE)
    body["default_pair_comparison"] = "existing-name-binding"
    (configured_root / catalog.RELATIVE).write_text(files.dumps(body))
    program = PROGRAM + '''
def compare(primitive, args):
    return compare_candidate_records({"pair_comparison": "invented-comparison",
        "when": [{"primitive": primitive, "args": args}]}, [(left, right)])
assert eligible() == [[True, False]]
assert waterfall_pass() == [[True, False]]
from edgar_warehouse.mdm.activation import check_name_binding_rule
rule = {"rule_id": "invented-rule", "pair_comparison": "invented-comparison",
    "applies_to_verdict": "invented-kind", "emits": ["bind"], "on_no_match": "wait",
    "source": "invented-right", "holder_source": "invented-left", "when": [
        {"primitive": "waterfall_pass@1", "args": {**names, "pass": "name only", "compare": None, "over_shared": 25,
                                                 "refused_flags": []}},
        {"primitive": "right_record_eligible@1", "args": eligibility},
        {"primitive": "holds_no_other_identifier@1", "args": {}}]}
check_name_binding_rule("invented-kind", rule, {})
for changed in ({**rule, "pair_comparison": "missing"},
                {**rule, "pair_comparison": "existing-name-binding"}):
    try:
        check_name_binding_rule("invented-kind", changed, {})
    except Conflict:
        pass
    else:
        raise AssertionError("Invalid comparison profile passed registration checks")
'''
    result = subprocess.run([sys.executable, "-c", program],
        env={**os.environ, "EDGAR_RULES_ROOT": str(configured_root)},
        capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("key,value", [
    ("eligibility_kind", "unconfigured-kind"), ("name_field", ""),
    ("left_address_fields", []), ("right_address_fields", ["duplicate", "duplicate"]),
    ("eligibility_categories", [None]), ("identifier_namespace", False),
])
def test_invalid_comparison_configuration_is_refused(configured_root, key, value):
    body = files.load(configured_root / catalog.RELATIVE)
    body["pair_comparisons"]["invented-comparison"][key] = value
    (configured_root / catalog.RELATIVE).write_text(files.dumps(body))
    with pytest.raises(ValueError, match="pair comparison"):
        catalog.load(configured_root)
