"""The configured source engine through its Python facade (mastering to-do 15).

The Rust acceptance suite (`crates/source-contract/tests/acceptance.rs`) proves
the readers and checks. These prove the facade: contracts as rules-file
dicts, Python custom steps, lookups, the records set aside and the error.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from edgar_warehouse.rules import steps
from edgar_warehouse.rules.source_engine import SourceEngine, SourceRejected

CRATE = Path(__file__).resolve().parents[2] / "crates" / "source-contract"
FIXTURES = CRATE / "tests" / "fixtures"
CODES = ["EXAMPLEREGISTRY00106", "EXAMPLEREGISTRY00203"]


def registry() -> SourceEngine:
    return SourceEngine(yaml.safe_load((FIXTURES / "registry.yaml").read_text()))


def xml() -> bytes:
    return (FIXTURES / "registry-two-records.xml").read_bytes()


def test_a_rules_file_contract_reads_its_rows():
    reading = registry().read(xml(), lookups={"eligible_codes": CODES})
    rows = reading.tables["registry_record"]
    assert [(r["ordinal"], r["registry_code"], r["name"], r["postal_code"]) for r in rows] == [
        (1, CODES[0], "Acme & Company", "10001"), (2, CODES[1], "Example Limited", None)]
    assert reading.deferred == []


def test_a_record_out_of_scope_is_set_aside_with_its_raw_record():
    reading = registry().read(xml(), lookups={"eligible_codes": {CODES[1]}})
    (record,) = reading.deferred
    assert (record["table"], record["ordinal"], record["reason"]) == (
        "registry_record", 1, "outside_approved_company_scope")
    # Shaped as the Python readers shape a record: text under `$`.
    assert record["raw"]["Code"] == {"$": CODES[0]}
    assert record["raw"]["Entity"]["LegalName"] == {"$": "Acme & Company", "@lang": "en"}


def test_a_failed_artifact_raises_with_its_code():
    with pytest.raises(SourceRejected) as error:
        registry().read(xml().replace(b"reg:RegistryData", b"reg:OtherData"), lookups={"eligible_codes": CODES})
    assert error.value.code == "wrong_root"
    with pytest.raises(SourceRejected, match="missing_lookup"):
        registry().read(xml())


def test_text_nullification_is_expressed_in_yaml_and_runs_through_the_facade():
    contract = yaml.safe_load((CRATE / "contracts" / "holdings" / "contract.yaml").read_text())
    data = (CRATE / "contracts" / "holdings" / "fixtures" / "one-row.xml").read_bytes()
    (row,) = SourceEngine(contract).read(data).tables["holding"]
    assert (row["security_code"], row["option_kind"], row["quantity"]) == ("000000AA0", None, 1200.0)


def test_a_step_missing_from_the_registry_is_refused_when_the_contract_loads():
    contract = {"read": {"format": "jsonl", "tables": {"rows": {"each": "record", "columns": {
        "a": {"custom": {"step": "nowhere@1", "inputs": {"value": {"text": {"path": "a"}}}}}}}}}}
    with pytest.raises(SourceRejected) as error:
        SourceEngine(contract)
    assert (error.value.code, error.value.detail) == ("contract", "no value step nowhere@1")


def test_a_step_that_fails_fails_the_artifact(monkeypatch):
    def broken(value):
        raise ValueError("no")

    monkeypatch.setitem(steps.STEPS, "broken@1", broken)
    contract = {"read": {"format": "jsonl", "tables": {"rows": {"each": "record", "columns": {
        "a": {"custom": {"step": "broken@1", "inputs": {"value": {"text": {"path": "a"}}}}}}}}}}
    with pytest.raises(SourceRejected) as error:
        SourceEngine(contract).read(b'{"a": "x"}\n')
    assert error.value.code == "step_failed" and "no" in error.value.detail


def test_a_lookup_given_as_one_string_is_refused():
    with pytest.raises(TypeError, match="one string"):
        registry().read(xml(), lookups={"eligible_codes": CODES[0]})
