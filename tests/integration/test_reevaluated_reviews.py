"""A record in review is decided again when what its rule reads changes, in the load itself (ticket mastering-revisions/03).

A Form 3, 4 or 5 states its issuer's trading symbol as a cross-reference, lookup only: it finds the Security that holds the
ticker. A record that went to review (two Securities held the ticker) states no identifier of its own, so an identifier arriving
at a golden record never woke it, and one a golden record gave up was never counted. The Merge Stage now wakes a waiting record
by the cross references it reads, counts an identifier a golden record gave up as changed, and closes the conflict a bound record
no longer has. Invented values only."""

from __future__ import annotations

from tests.integration import test_mdm_postgres as core
from tests.integration.test_form4_security_ticker import FORM4, ONE, OPENFIGI, TWO, form4, load, openfigi, policy_body
from tests.integration.test_openfigi_security import bound
from tests.support import masters

KEY = '["1234567","EXA","Class A Common Stock"]'


def later(cusip: str, ticker: str, revision: int) -> dict:
    """OpenFIGI's answer for `cusip` delivered again as a later revision, under another ticker."""
    return core.source(key=cusip, source_code=OPENFIGI, kind="security", revision=revision,
                       fields={"name_of_issuer": "Example Corp."}, identifiers={"cusip": cusip, "ticker": ticker},
                       provenance={"matching": {"found": ["listed"]}})


def test_a_record_in_review_for_a_reused_ticker_binds_when_one_security_gives_the_ticker_up(database):
    load(database, [openfigi(ONE, "EXA"), openfigi(TWO, "EXA")], [form4("EXA")])
    assert bound(database, FORM4, KEY) is None
    assert sorted(masters.reviews(database.application)) == ["binding_required", "conflicting_identifiers"]
    masters.seed(database.application, [later(TWO, "EXB", 2)], policy_body())  # no delivery of the Form 4 record
    assert bound(database, FORM4, KEY) == bound(database, OPENFIGI, ONE) is not None
    assert masters.reviews(database.application) == []


def test_a_record_still_held_by_two_securities_stays_in_review_as_one_review(database):
    load(database, [openfigi(ONE, "EXA"), openfigi(TWO, "EXA")], [form4("EXA")])
    masters.seed(database.application, [later(TWO, "EXA", 2)], policy_body())  # the same ticker, delivered again
    assert bound(database, FORM4, KEY) is None
    assert sorted(masters.reviews(database.application)) == ["binding_required", "conflicting_identifiers"]


def test_a_record_already_bound_is_left_as_it_is(database):
    load(database, [openfigi(ONE, "EXA")], [form4("EXA")])
    held = bound(database, FORM4, KEY)
    assert held is not None
    masters.seed(database.application, [later(ONE, "EXC", 2)], policy_body())
    assert bound(database, FORM4, KEY) == held and masters.reviews(database.application) == []
