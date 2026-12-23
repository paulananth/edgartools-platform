"""The company facts source extract (`sources/sec.company-facts/facts.yaml`, ticket 45).

Every filed fact of every taxonomy lands, none of them listed; every figure
exact, a bigint or a big decimal, never a float (tickets 128 and 134; operator,
2026-10-22: "For financial projects never use integer's use only bigint or big
decimal"). A file of another shape is refused. Every name and
number here is invented.
"""
import json
from decimal import Decimal

import pytest

from bezalel.rules import files
from bezalel.rules.source_engine import SourceEngine, SourceRejected

CONTRACT = files.load(files.sources_root() / "sec.company-facts" / "facts.yaml")


def document(cik=123, taxonomy="us-gaap", units=None) -> bytes:
    units = units if units is not None else {"USD": [{"start": "2025-01-01", "end": "2025-12-31", "val": 1500,
                                                     "accn": "0000000000-26-000001", "fy": 2025, "fp": "FY",
                                                     "form": "10-K", "filed": "2026-02-01"}]}
    return json.dumps({"cik": cik, "entityName": "Example Widgets Inc",
                       "facts": {taxonomy: {"Revenues": {"label": "Revenues", "description": "An invented description.",
                                                         "units": units}}}}).encode()


def read(raw: bytes) -> dict:
    return SourceEngine(CONTRACT).read(raw).tables


@pytest.mark.parametrize("taxonomy", ["us-gaap", "ifrs-full", "dei", "an-invented-taxonomy"])
def test_the_facts_of_any_taxonomy_land_with_no_list_of_them(taxonomy):
    [row] = read(document(taxonomy=taxonomy))["company_fact"]
    assert (row["taxonomy"], row["concept"], row["reported_amount"]) == (taxonomy, "Revenues", 1500)


@pytest.mark.parametrize("cik", [123, "0000000123", "0000123"])
def test_the_cik_is_one_key_whether_filed_as_a_number_or_as_padded_text(cik):
    [row] = read(document(cik=cik))["company_fact"]
    assert row["company_key"] == "0000000123"


def test_every_figure_is_exact_never_a_float():
    figures = ["2.50", "0.1000000000000000055511151231257827", "12345678901234567.89", "-0.000001",
               "123456789012345678901", "1500"]
    raw = document(units={"USD": [{"end": "2025-12-31", "val": "FIGURE", "accn": "a", "filed": "2026-02-01"}]})
    for figure in figures:
        [row] = read(raw.replace(b'"FIGURE"', figure.encode()))["company_fact"]
        amount = row["reported_amount"]
        assert not isinstance(amount, float), figure
        assert str(amount) == figure, "the filed digits are kept as filed"


def test_a_fact_lands_with_every_field_silver_needs():
    fact = {"start": "2025-01-01", "end": "2025-12-31", "val": 1500, "accn": "0000000000-26-000001", "fy": 2025,
            "fp": "FY", "form": "10-K", "filed": "2026-02-01", "frame": "CY2025"}
    [row] = read(document(units={"USD": [fact]}))["company_fact"]
    assert (row["unit"], row["currency"], row["period"], row["accession_number"], row["form"]) == (
        "USD", "USD", "2025-01-01/2025-12-31", "0000000000-26-000001", "10-K")


@pytest.mark.parametrize("raw", [
    b'[]', b'{"cik": 1, "facts": []}', b'{"facts": {"us-gaap": {}}}', b'{"cik": null, "facts": {}}',
    b'{"cik": 1, "facts": {"us-gaap": [1]}}', b'{"cik": 1, "facts": {"new": null}}', b'{"cik": 1, "facts": {"new": "x"}}',
    b'{"cik": 1, "facts": {"us-gaap": {"Revenues": {"label": "x"}}}}',
    b'{"cik": 1, "facts": {"us-gaap": {"Revenues": {"units": []}}}}',
    b'{"cik": 1, "facts": {"us-gaap": {"Revenues": 5}}}'])
def test_a_file_of_another_shape_is_refused_never_dropped(raw):
    with pytest.raises(SourceRejected):
        read(raw)


def test_an_empty_document_lands_nothing_and_a_concept_with_no_facts_lands():
    assert all(rows == [] for rows in read(b"{}").values())
    assert read(document(units={}))["company_fact"] == []
