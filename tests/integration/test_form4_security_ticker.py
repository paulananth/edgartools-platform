"""Real PG16: an issuer's filed trading symbol finds its Security (ticket 24).

Operator, 2026-11-04, "Yes, Form 4 route only": `ticker` is an identifier of Security that
OpenFIGI issues; a Form 3, 4 or 5 files the issuer's symbol as a cross-reference, lookup only.
The Merge Stage rule `form4-security-ticker`:
- binds the filing's Security record to the one Security that holds the ticker, and gives that
  Security nothing (the symbol is never its identifier);
- waits when no Security holds the ticker, and creates no Security;
- sends the record to review when several Securities hold the ticker (a reused ticker).
The rule is switched on in a copy of the policy only, the ticker contract given a fixture
verification there. Invented values only.
"""

from __future__ import annotations

from bezalel.mdm import adapters
from bezalel.rules import files
from tests.integration import test_mdm_postgres as core
from tests.integration.test_openfigi_security import bound, securities
from tests.support import policy_layers
from tests.support import masters

OPENFIGI = "openfigi.security.v4"
FORM4 = "sec.ownership.security.v2"
ONE, TWO, THREE = "ZZ0000013", "ZZ0000021", "ZZ0000039"  # invented CUSIPs, check digits valid


def policy_body() -> dict:
    body = policy_layers.with_rules_on(
        files.policy(), "security", "openfigi-security-cusip", "form4-security-ticker")
    return body


def openfigi(cusip: str, ticker: str) -> dict:
    return core.source(key=cusip, source_code=OPENFIGI, kind="security",
                       fields={"name_of_issuer": "Example Corp."},
                       identifiers={"cusip": cusip, "ticker": ticker}, provenance={"matching": {"found": ["listed"]}})


def form4(symbol: str, title: str = "Class A Common Stock", issuer: str = "1234567") -> dict:
    return core.source(key=f'["{issuer}","{symbol}","{title}"]', source_code=FORM4, kind="security",
                       fields={},
                       cross_references={"ticker": symbol,
                                         "issuer_symbol_id": adapters.FORMATS["issuer_symbol_id@1"]({"issuer_cik": issuer, "symbol": symbol})})


def load(database, openfigi_records: list[dict], form4_records: list[dict]):
    policy = policy_body()
    masters.seed(database.application, openfigi_records, policy)
    masters.seed(database.application, form4_records, policy)


def test_a_filed_symbol_finds_the_one_security_holding_its_ticker_and_makes_nothing(database):
    load(database, [openfigi(ONE, "EXA"), openfigi(TWO, "EXB")], [form4("EXA")])
    found = securities(database)
    assert len(found) == 2
    key = '["1234567","EXA","Class A Common Stock"]'
    assert bound(database, FORM4, key) == bound(database, OPENFIGI, ONE) is not None
    # The symbol is the filer's copy: the Security keeps its own identifiers.
    assert found[bound(database, FORM4, key)]["identifiers"] == {"cusip": [ONE], "ticker": ["EXA"]}


def test_a_reused_ticker_held_by_two_securities_goes_to_review(database):
    load(database, [openfigi(ONE, "EXA"), openfigi(TWO, "EXA")], [form4("EXA")])
    assert len(securities(database)) == 2
    assert bound(database, FORM4, '["1234567","EXA","Class A Common Stock"]') is None
    # The symbol reaches two Securities: it waits for review.
    assert "conflicting_identifiers" in masters.reviews(database.application)


def of_issuer(record: dict) -> dict:
    """The record with its issuer's stock id beside what it carries."""
    stated = adapters.FORMATS["issuer_stock_id@1"]({"issuer_cik": "1234567"})
    return core.source(key=record["record_key"], source_code=record["source_code"], kind="security",
                       fields={k: v["value"] for k, v in record["fields"].items()}, identifiers=record.get("identifiers", {}),
                       cross_references={**record.get("cross_references", {}), "issuer_stock": stated},
                       provenance=record.get("provenance", {}))


def test_a_symbol_no_security_holds_creates_and_joins_nothing(database):
    """A Form 4 identifies its issuer and no security (data-gaps 45): on the real policy neither the symbol nor the
    issuer's one common stock places it."""
    masters.seed(database.application, [of_issuer(openfigi(ONE, "EXA"))], files.policy())
    masters.seed(database.application, [of_issuer(form4("EXZ", "Common Stock"))], files.policy())
    assert len(securities(database)) == 1
    assert bound(database, FORM4, '["1234567","EXZ","Common Stock"]') is None


def test_a_filing_never_joins_by_the_issuer_and_symbol_another_filing_holds(database):
    """A Security already made for an issuer and symbol gains no filing by them."""
    policy = files.policy()
    policy["kinds"]["security"]["rules"].append(
        {"rule_id": "invented-issuer-symbol", "version": "1", "family": "exact_name_binding", "source": FORM4,
         "holder_sources": [], "applies_to_verdict": "security", "emits": ["bind"], "key": "issuer_symbol_id@1",
         "cross_reference": "issuer_symbol_id", "on_no_match": "mint", "on_several": "review"})
    policy["automatic_rules"].append({"kind": "security", "family": "exact_name_binding", "verdict": "bind",
                                      "rule_id": "invented-issuer-symbol", "rule_version": "1"})
    masters.seed(database.application, [form4("EXZ")], policy)
    masters.seed(database.application, [form4("EXZ", "Series B Preferred")], files.policy())
    assert bound(database, FORM4, '["1234567","EXZ","Series B Preferred"]') is None
