"""N-CEN writes a CRD as nine digits; both adviser readings store it as Form ADV writes it, so one adviser is one Company
and the fund's link starts at the adviser's own record. Every value is invented."""

import json

import pytest

from bezalel.rules import files
from bezalel.rules.source_engine import SourceEngine

ROW = {"FUND_ID": "F1", "CRD_NUM": "000000117", "ADVISER_NAME": "Invented Adviser", "ADVISER_LEI": "", "ADVISER_TYPE": "Advisor"}


def tables(contract):
    """The reading of one row: the file's framing is the worker's."""
    return {"execution": contract["execution"], "read": {key: part for key, part in contract["read"].items() if key != "stream"}}


def adviser():
    return tables(files.source("sec.ncen.adviser"))


def fund_advisers():
    return tables(files.load(files.sources_root() / "sec.ncen.fund/advisers.yaml"))


@pytest.mark.parametrize("contract, lookups", [
    (adviser, {"lookups": {"filed": [("F1", "2026-01-02T00:00:00+00:00")]}}), (fund_advisers, {})])
@pytest.mark.parametrize("filed, stored", [("000000117", "117"), ("117", "117"), ("000000100", "100"), ("000000000", "0")])
def test_a_crd_is_stored_without_its_leading_zeros(contract, lookups, filed, stored):
    found = SourceEngine(contract()).read(json.dumps({**ROW, "CRD_NUM": filed}).encode(), **lookups)
    assert [row["crd"] for row in found.tables["adviser"]] == [stored]
