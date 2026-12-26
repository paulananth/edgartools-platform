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



def creating_policy() -> dict:
    return policy_layers.with_rules_on(policy_body(), "security", "form4-security-issuer-symbol")


def load_creating(database, openfigi_records: list[dict], form4_records: list[dict]):
    policy = creating_policy()
    masters.seed(database.application, openfigi_records, policy)
    masters.seed(database.application, form4_records, policy)


def test_a_symbol_no_security_holds_creates_one_security_for_the_issuer_and_symbol(database):
    """Step 1: a record is never left without a golden record when a creation rule says create."""
    load_creating(database, [openfigi(ONE, "EXA")],
                  [form4("EXZ"), form4("EXZ", "Series B Preferred"), form4("EXZ", issuer="7654321")])
    assert len(securities(database)) == 3  # the held Security, and one for each issuer's EXZ
    same = {bound(database, FORM4, f'["1234567","EXZ","{t}"]') for t in ("Class A Common Stock", "Series B Preferred")}
    other = bound(database, FORM4, '["7654321","EXZ","Class A Common Stock"]')
    assert len(same) == 1 and None not in same and other is not None and other not in same  # one issuer, one Security


def test_a_held_symbol_still_joins_its_security_and_creates_none(database):
    load_creating(database, [openfigi(ONE, "EXA")], [form4("EXA")])
    assert len(securities(database)) == 1
    assert bound(database, FORM4, '["1234567","EXA","Class A Common Stock"]') == bound(database, OPENFIGI, ONE) is not None


def stock_policy() -> dict:
    return policy_layers.with_rules_on(creating_policy(), "security", "form4-security-issuer-symbol-held",
                                       "form4-security-issuer-stock")


def of_issuer(cik: str) -> dict:
    return {"issuer_stock": adapters.FORMATS["issuer_stock_id@1"]({"issuer_cik": cik})}


def stock(cusip: str, ticker: str, cik: str = "1234567") -> dict:
    record = openfigi(cusip, ticker)
    return core.source(key=cusip, source_code=OPENFIGI, kind="security", fields=record["fields"],
                       identifiers={"cusip": cusip, "ticker": ticker}, cross_references=of_issuer(cik),
                       provenance={"matching": {"found": ["listed"]}})


def common_form4(symbol: str, cik: str = "1234567", title: str = "Common Stock") -> dict:
    record = form4(symbol, title, cik)
    return core.source(key=f'["{cik}","{symbol}","{title}"]', source_code=FORM4, kind="security", fields={},
                       cross_references={**record["cross_references"], **of_issuer(cik)})


def test_a_filing_under_another_symbol_joins_the_issuers_one_common_stock(database):
    masters.seed(database.application, [stock(ONE, "EXA")], stock_policy())
    masters.seed(database.application, [common_form4("EXOLD")], stock_policy())
    assert len(securities(database)) == 1
    assert bound(database, FORM4, '["1234567","EXOLD","Common Stock"]') == bound(database, OPENFIGI, ONE) is not None


def preferred_form4(symbol: str, title: str) -> dict:
    record = form4(symbol, title)
    return core.source(key=f'["1234567","{symbol}","{title}"]', source_code=FORM4, kind="security", fields={},
                       cross_references=record["cross_references"])


def test_a_symbol_a_security_already_holds_never_gains_a_second_holder(database):
    """A filing under a held symbol joins its holder, so later filings under that symbol find one Security, not two."""
    masters.seed(database.application, [stock(ONE, "EXA")], stock_policy())
    for record in (preferred_form4("EXOLD", "Series A Preferred Stock"), common_form4("EXOLD"),
                   preferred_form4("EXOLD", "Series B Preferred Stock")):
        masters.seed(database.application, [record], stock_policy())
    held = {bound(database, FORM4, f'["1234567","EXOLD","{title}"]')
            for title in ("Series A Preferred Stock", "Common Stock", "Series B Preferred Stock")}
    assert len(held) == 1 and None not in held
    assert "ambiguous_name_match" not in masters.reviews(database.application)


def test_an_issuer_with_two_common_stocks_sends_the_filing_to_review(database):
    masters.seed(database.application, [stock(ONE, "EXA"), stock(TWO, "EXB")], stock_policy())
    masters.seed(database.application, [common_form4("EXOLD")], stock_policy())
    assert len(securities(database)) == 2
    assert bound(database, FORM4, '["1234567","EXOLD","Common Stock"]') is None
    assert "ambiguous_name_match" in masters.reviews(database.application)


def test_an_issuer_with_no_common_stock_still_gets_one_security(database):
    masters.seed(database.application, [stock(ONE, "EXA", cik="7654321")], stock_policy())
    masters.seed(database.application, [common_form4("EXOLD")], stock_policy())
    assert len(securities(database)) == 2
    assert bound(database, FORM4, '["1234567","EXOLD","Common Stock"]') not in (None, bound(database, OPENFIGI, ONE))


def test_a_filing_naming_no_common_stock_in_the_same_load_makes_no_second_security(database):
    masters.seed(database.application, [stock(ONE, "EXA")], stock_policy())
    masters.seed(database.application, [common_form4("EXOLD"), form4("EXOLD", "Series A Preferred")], stock_policy())
    assert len(securities(database)) == 1
