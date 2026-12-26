"""A security known only from a Form 4 is named "Company/symbol" (operator, 2026-12-24).

It states the name under `name_of_issuer`, the Security's name field, where the Form 4 feed ranks last: a security any
other source names keeps that name. Invented values only.
"""

from __future__ import annotations

import re

import pytest

from bezalel.mdm import adapters
from bezalel.mdm.evidence import assertion
from bezalel.mdm.survivorship import current_claims, select_fields
from bezalel.rules import files
from bezalel.rules.source_engine import SourceEngine
from tests.support.ownership_documents import FOLDER, document, filing, submission

CODE = "sec.ownership.security.v2"
PUBLICATION = {"publication_key": "invented", "revision": 1, "artifact_sha256": "a" * 64, "member": "invented"}


@pytest.mark.parametrize("issuer, symbol, expected", [
    ("Example Widgets Inc", "exw", "Example Widgets Inc/EXW"),
    ("", "EXW", None),
])
def test_a_form_4_security_is_named_by_its_company_and_symbol(issuer, symbol, expected):
    body = filing(symbol=symbol).replace(b"Example Widgets Inc", issuer.encode())
    sgml = submission(document(b"form4.xml", b"<XML>\n" + body + b"</XML>"),
                      header=b"ACCESSION NUMBER:\t0000000000-26-000001\nFILED AS OF DATE:\t20260106\n")
    read = SourceEngine(files.load(FOLDER / "ownership-security-sgml.yaml")).read(sgml)
    row, = read.tables["security_record"]
    record = adapters.normalize(row["record"], source_code=CODE, publication=PUBLICATION, policy=files.policy(),
                                contract=files.source("sec.ownership")["dataset_contracts"][CODE]["contract"])
    assert record["fields"].get("name_of_issuer", {}).get("value") == expected


def read_record(body: bytes) -> dict:
    sgml = submission(document(b"form4.xml", b"<XML>\n" + body + b"</XML>"),
                      header=b"ACCESSION NUMBER:\t0000000000-26-000001\nFILED AS OF DATE:\t20260106\n")
    row, = SourceEngine(files.load(FOLDER / "ownership-security-sgml.yaml")).read(sgml).tables["security_record"]
    return row["record"]


def lines(table: str, *titles: str) -> bytes:
    inner = "".join(f"<{table}><securityTitle><value>{t}</value></securityTitle></{table}>" for t in titles)
    return f"<nonDerivativeTable>{inner}</nonDerivativeTable>".encode()


@pytest.mark.parametrize("table, titles, states_issuer", [
    ("nonDerivativeTransaction", ["Common Stock, par value $0.01"], True),
    ("nonDerivativeTransaction", ["Class A Common Stock"], False),
    ("nonDerivativeTransaction", ["Class B Common Stock", "Common Stock"], True),
    ("nonDerivativeTransaction", ["Series A Common Stock"], False),
    ("nonDerivativeTransaction", ["Series A Preferred Stock", "Ordinary Shares"], True),
    ("nonDerivativeHolding", ["common stock"], True),
    ("nonDerivativeTransaction", ["Series A Preferred Stock"], False),
    ("nonDerivativeTransaction", ["Series A Preferred Stock (convertible into Common Stock)"], False),
    ("nonDerivativeTransaction", ["Warrants to purchase Common Stock"], False),
    ("nonDerivativeTransaction", ["Common Units"], False),
    ("nonDerivativeTransaction", ["Depositary Shares representing Ordinary Shares"], False),
    ("nonDerivativeTransaction", ["Warrants to purchase Common Stock", "Common Stock"], True),
])
def test_a_form_4_states_its_issuers_stock_only_where_a_line_names_common_or_ordinary(table, titles, states_issuer):
    body = re.sub(rb"<nonDerivativeTable>.*</nonDerivativeTable>", lines(table, *titles), filing(symbol="EXW"), flags=re.S)
    stated = read_record(body).get("stock_of")
    assert bool(stated) is states_issuer
    if states_issuer:
        assert stated["issuer_cik"] == "0000000001"


@pytest.mark.parametrize("untitled", [
    "<nonDerivativeTransaction></nonDerivativeTransaction>",
    '<nonDerivativeTransaction><securityTitle><footnoteId id="F1"/></securityTitle></nonDerivativeTransaction>',
    "<nonDerivativeTransaction><securityTitle><value/></securityTitle></nonDerivativeTransaction>",
])
def test_a_line_with_no_title_never_refuses_the_filing(untitled):
    good = "<nonDerivativeTransaction><securityTitle><value>Common Stock</value></securityTitle></nonDerivativeTransaction>"
    body = re.sub(rb"<nonDerivativeTable>.*</nonDerivativeTable>",
                  f"<nonDerivativeTable>{untitled}{good}</nonDerivativeTable>".encode(), filing(symbol="EXW"), flags=re.S)
    assert read_record(body)["stock_of"] == {"issuer_cik": "0000000001"}


def test_another_sources_name_stands_over_the_form_4_name():
    at = "2026-01-05T00:00:00+00:00"
    records = [assertion(source_code=source, record_key="1", publication_key="invented", revision=1, effective_at=at,
                         kind="security", fields={"name_of_issuer": name})
               for source, name in ((CODE, "Example Widgets Inc/EXW"), ("sec.thirteenf.securities.v2", "EXAMPLE WIDGETS"))]
    fields, *_ = select_fields("security", [r["subject"] for r in records], current_claims(records, at, set()),
                               files.policy(), [], as_of=at, policy_digest="invented")
    assert fields["name_of_issuer"]["value"] == "EXAMPLE WIDGETS"
