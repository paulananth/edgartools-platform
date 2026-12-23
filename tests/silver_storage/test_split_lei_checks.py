"""An LEI column's failures are counted apart: the N/A stand-in, a wrong shape and a wrong check digit; invented values."""
import pytest
import yaml

from bezalel.control_contract import Blocked
from bezalel.rules import files
from bezalel.silver_writer import checks

LEI = "5493001KJTIIGC8Y1R12"          # a valid LEI
WRONG_DIGIT = "5493001KJTIIGC8Y1R13"  # the right shape, a wrong check digit


def spec():
    return yaml.safe_load((files.INSTALL / "sources" / "sec.ncen.fund" / "silver-ncen_fund_custodian.yaml").read_text())


def counts(values):
    _, report = checks.run(spec(), [{"custodian_lei": v} for v in values])
    return {name: found["rows_failed"] for name, found in report["checks"].items() if name.startswith("custodian_lei_")}


def test_each_kind_of_failure_is_counted_in_its_own_check_and_a_valid_lei_in_none():
    values = [LEI, "N/A", "N/A", WRONG_DIGIT, "X1234567", None, "  "]

    assert counts(values) == {"custodian_lei_is_given_not_na": 2, "custodian_lei_is_18_letters_or_digits_then_2_digits": 1, "custodian_lei_last_2_digits_match_the_other_18": 1}


def test_the_spec_checks_run_on_the_columns():
    held = spec()
    checks.check(held, [c["name"] for c in held["columns"]])


def table(*dq_checks):
    from tests.silver_storage.test_check_kinds import table as base
    return base(*dq_checks)


ITEM = {"id": "shape", "check": "identifier", "column": "label", "type": "lei", "refused_as": "format",
        "stand_ins": ["N/A"], "why": "An LEI shape.", "on_fail": "flag"}


@pytest.mark.parametrize("item, message", [
    ({**ITEM, "refused_as": "length"}, "refused_as"),
    ({**ITEM, "type": "name_id", "refused_as": "checksum"}, "no check digit"),
    ({**ITEM, "stand_ins": []}, "lists words"),
    ({**ITEM, "stand_ins": [3]}, "lists words"),
    ({"id": "words", "check": "stand_in", "column": "label", "values": [], "why": "w", "on_fail": "flag"}, "lists words"),
    ({"id": "words", "check": "stand_in", "column": "cash_pct", "values": ["N/A"], "why": "w", "on_fail": "flag"}, "VARCHAR"),
    ({"id": "words", "check": "stand_in", "column": "label", "why": "w", "on_fail": "flag"}, "its own keys"),
])
def test_a_check_that_cannot_run_is_refused(item, message):
    with pytest.raises(Blocked, match=message):
        checks.check(table(item), ["unit_id", "cash_pct", "other_pct", "label"])


# Each N-CEN table that names a party by LEI: its source, table, LEI column, and whether the check digit is checked as well.
LEI_COLUMNS = [
    ("sec.ncen.fund", "ncen_fund_broker_dealer", "broker_dealer_lei", True),
    ("sec.ncen.fund", "ncen_fund_collateral_manager", "collateral_manager_lei", True),
    ("sec.ncen.fund", "ncen_fund_foreign_investment", "foreign_subsidiary_lei", True),
    ("sec.ncen.fund", "ncen_fund_servicing_agent", "agent_lei", True),
    ("sec.ncen.fund", "ncen_fund_feeder_fund", "registered_fund_lei", False),
    ("sec.ncen.fund", "ncen_fund_feeder_fund", "unregistered_fund_lei", False),
    ("sec.ncen.registrant", "ncen_registrant_accountant", "pub_accountant_lei", True),
    ("sec.ncen.registrant", "ncen_registrant_underwriter", "underwriter_lei", False),
    ("sec.ncen.registrant", "ncen_unit_trust_administrator", "uit_admin_lei", True),
    ("sec.ncen.registrant", "ncen_unit_trust_depositor", "depositor_lei", True),
]


@pytest.mark.parametrize("source, table, column, digit", LEI_COLUMNS)
def test_a_party_named_by_lei_counts_its_n_a_and_its_wrong_check_digit(source, table, column, digit):
    held = yaml.safe_load((files.INSTALL / "sources" / source / f"silver-{table}.yaml").read_text())

    _, report = checks.run(held, [{column: v} for v in [LEI, "N/A", "N/A", WRONG_DIGIT, None]])

    found = {name: item["rows_failed"] for name, item in report["checks"].items() if name.startswith(column + "_")}
    assert found == {f"{column}_is_given_not_na": 2, **({f"{column}_last_2_digits_match_the_other_18": 1} if digit else {})}


# Each N-CEN identifier column where a filer writes N/A, or all zeros, for none: its source, table, column and the words it counts.
NONE_WORDS = [
    ("sec.ncen.fund", "ncen_fund_broker_dealer", "crd_num", ["N/A", "000000000"]),
    ("sec.ncen.registrant", "ncen_registrant_director", "crd_number", ["N/A", "000000000"]),
    ("sec.ncen.registrant", "ncen_registrant_compliance_officer", "crd_number", ["N/A", "000000000"]),
    ("sec.ncen.registrant", "ncen_registrant_compliance_officer_employer", "cco_employer_id", ["N/A", "00-0000000"]),
    ("sec.ncen.registrant", "ncen_registrant_underwriter", "crd_num", ["N/A"]),
    ("sec.ncen.fund", "ncen_fund_credit_line_user", "sec_file_num", ["N/A"]),
    ("sec.ncen.fund", "ncen_fund_feeder_fund", "registered_file_num", ["N/A"]),
    ("sec.ncen.fund", "ncen_fund_feeder_fund", "registered_series_id", ["N/A"]),
    ("sec.ncen.registrant", "ncen_registrant_series", "series_id", ["N/A"]),
]


@pytest.mark.parametrize("source, table, column, words", NONE_WORDS)
def test_an_identifier_a_filer_leaves_as_n_a_or_zeros_is_counted_apart(source, table, column, words):
    held = yaml.safe_load((files.INSTALL / "sources" / source / f"silver-{table}.yaml").read_text())

    _, report = checks.run(held, [{column: v} for v in ["123456789", *words, None]])

    found = {name: item["rows_failed"] for name, item in report["checks"].items() if name.startswith(column + "_is_")}
    assert list(found.values()) == [len(words)]
