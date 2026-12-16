"""An N-CEN state is a country code, a hyphen and a subdivision; a country is a two-character code; a swapped pair is counted."""
import pytest
import yaml

from bezalel.rules import files
from bezalel.silver_writer import checks

STATE_CHECK, COUNTRY_CHECK = "state_is_a_country_dash_subdivision_code", "country_is_a_two_character_code"

# Each N-CEN table that gives a state and a country: its source and table.
TABLES = [
    ("sec.ncen.adviser", "ncen_fund_adviser"),
    ("sec.ncen.fund", "ncen_fund_administrator"),
    ("sec.ncen.fund", "ncen_fund_broker"),
    ("sec.ncen.fund", "ncen_fund_broker_dealer"),
    ("sec.ncen.fund", "ncen_fund_custodian"),
    ("sec.ncen.fund", "ncen_fund_pricing_service"),
    ("sec.ncen.fund", "ncen_fund_principal_transaction"),
    ("sec.ncen.fund", "ncen_fund_servicing_agent"),
    ("sec.ncen.fund", "ncen_fund_transfer_agent"),
    ("sec.ncen.registrant", "ncen_registrant"),
    ("sec.ncen.registrant", "ncen_registrant_accountant"),
    ("sec.ncen.registrant", "ncen_registrant_compliance_officer"),
    ("sec.ncen.registrant", "ncen_registrant_record_location"),
    ("sec.ncen.registrant", "ncen_registrant_underwriter"),
    ("sec.ncen.registrant", "ncen_unit_trust_administrator"),
    ("sec.ncen.registrant", "ncen_unit_trust_depositor"),
    ("sec.ncen.registrant", "ncen_unit_trust_sponsor"),
    ("sec.ncen.registrant", "ncen_unit_trust_trustee"),
]


def spec(source, table):
    return yaml.safe_load((files.INSTALL / "sources" / source / f"silver-{table}.yaml").read_text())


def failed(source, table, pairs):
    _, report = checks.run(spec(source, table), [{"state": s, "country": c} for s, c in pairs])
    return {name: report["checks"][name]["rows_failed"] for name in (STATE_CHECK, COUNTRY_CHECK)}


@pytest.mark.parametrize("source, table", TABLES)
def test_a_swapped_state_and_country_fail_and_a_right_pair_an_empty_state_and_an_edgar_code_pass(source, table):
    right, swapped = ("US-NY", "US"), ("US", "US-NY")
    pairs = [right, right, swapped, (None, "GB"), ("", "X1"), ("PR", None), ("CA", "CA")]

    assert failed(source, table, pairs) == {STATE_CHECK: 3, COUNTRY_CHECK: 1}


@pytest.mark.parametrize("source, table", TABLES)
def test_the_checks_run_on_the_columns(source, table):
    held = spec(source, table)
    checks.check(held, [c["name"] for c in held["columns"]])
