"""Real PG16: a filed CUSIP and ISIN on two Securities bind by the CUSIP (ticket 138 part A2b).

The operator, 2026-10-25: "bind by CUSIP if matches if not then try isin"; "cusip is a
seperate than isin it can never be merges". An N-PORT holding filing a CUSIP one Security
holds and an ISIN another holds binds to the CUSIP's; the ISIN stays the other's: it is
withheld from the bound Security's identifiers and from every holder lookup, so a later
holding filing only that ISIN finds its own Security. Invented values only.
"""

from __future__ import annotations

import copy

from tests.integration import test_mdm_postgres as core
from tests.integration import test_openfigi_security as figi
from tests.support import masters

NPORT = figi.NPORT_ISIN  # sec.nport.security.v2, the N-PORT Security contract
CUSIP, ISIN = figi.EQUITY, figi.ISIN


def holding(key, revision=1, **identifiers):
    return core.source(key=key, source_code=NPORT, kind="security", revision=revision,
                       fields={"name_of_issuer": "EXAMPLE CORP"}, identifiers=identifiers)


def reviews(database):
    return masters.reviews(database.application)


def test_a_filed_cusip_and_isin_on_two_securities_bind_by_the_cusip(database):
    policy = figi.load(database, [[holding("by-cusip", cusip=CUSIP), holding("by-isin", isin=ISIN)]])
    by_cusip, by_isin = figi.bound(database, NPORT, "by-cusip"), figi.bound(database, NPORT, "by-isin")
    assert None not in (by_cusip, by_isin) and by_cusip != by_isin
    both = holding("both", cusip=CUSIP, isin=ISIN)
    masters.seed(database.application, [both], policy)
    assert figi.bound(database, NPORT, "both") == by_cusip and not reviews(database)
    securities = figi.securities(database)
    # The ISIN stays the other Security's: never on two.
    assert securities[by_cusip]["identifiers"] == {"cusip": [CUSIP]}
    assert securities[by_isin]["identifiers"] == {"isin": [ISIN]}
    # A holding filing only the ISIN finds its own Security, not an ambiguous pair.
    masters.seed(database.application, [holding("isin-later", isin=ISIN)], policy)
    assert figi.bound(database, NPORT, "isin-later") == by_isin and not reviews(database)
    # The same holding again gives its Security nothing it withheld.
    masters.seed(database.application, [holding("both", revision=2, cusip=CUSIP, isin=ISIN)], policy)
    assert figi.securities(database)[by_cusip]["identifiers"] == {"cusip": [CUSIP]} and not reviews(database)
    assert len(figi.securities(database)) == 2


def test_two_cusips_filing_one_isin_in_one_batch_leave_it_on_one_security(database):
    policy = figi.load(database, [[holding("one", cusip=CUSIP), holding("two", cusip=figi.BROKEN)]])
    masters.seed(database.application, [holding("one", revision=2, cusip=CUSIP, isin=ISIN),
                                        holding("two", revision=2, cusip=figi.BROKEN, isin=ISIN)], policy)
    held = [body["identifiers"].get("isin") for body in figi.securities(database).values()]
    assert held.count([ISIN]) == 1 and held.count(None) == 1


def test_a_security_already_mastered_never_gains_an_isin_another_holds(database):
    policy = figi.load(database, [[holding("holder", cusip=CUSIP, isin=ISIN), holding("other", cusip=figi.BROKEN)]])
    masters.seed(database.application, [holding("other", revision=2, cusip=figi.BROKEN, isin=ISIN)], policy)
    securities = figi.securities(database)
    assert securities[figi.bound(database, NPORT, "holder")]["identifiers"] == {"cusip": [CUSIP], "isin": [ISIN]}
    assert securities[figi.bound(database, NPORT, "other")]["identifiers"] == {"cusip": [figi.BROKEN]}


def test_an_isin_already_on_two_securities_leaves_the_newer_one_when_it_files_again(database):
    """Stores hold such pairs: the older Security keeps the ISIN, the newer loses it at its next record."""
    policy = figi.load(database, [[holding("older", cusip=CUSIP, isin=ISIN)]])
    before = copy.deepcopy(policy)
    del before["kinds"]["security"]["identifiers"]["isin"]["held_once"]
    masters.seed(database.application, [holding("newer", cusip=figi.BROKEN)], before)
    masters.seed(database.application, [holding("newer", revision=2, cusip=figi.BROKEN, isin=ISIN)], before)
    older, newer = figi.bound(database, NPORT, "older"), figi.bound(database, NPORT, "newer")
    assert figi.securities(database)[newer]["identifiers"]["isin"] == [ISIN]  # the pair as the store holds it
    masters.seed(database.application, [holding("newer", revision=3, cusip=figi.BROKEN, isin=ISIN)], policy)
    assert figi.securities(database)[older]["identifiers"] == {"cusip": [CUSIP], "isin": [ISIN]}
    assert figi.securities(database)[newer]["identifiers"] == {"cusip": [figi.BROKEN]}


def test_an_isin_its_holder_stops_stating_goes_to_the_record_that_states_it(database):
    policy = figi.load(database, [[holding("a", cusip=CUSIP, isin=ISIN), holding("b", cusip=figi.BROKEN)]])
    masters.seed(database.application, [holding("a", revision=2, cusip=CUSIP),
                                        holding("b", revision=2, cusip=figi.BROKEN, isin=ISIN)], policy)
    securities = figi.securities(database)
    assert securities[figi.bound(database, NPORT, "a")]["identifiers"] == {"cusip": [CUSIP]}
    assert securities[figi.bound(database, NPORT, "b")]["identifiers"] == {"cusip": [figi.BROKEN], "isin": [ISIN]}


def test_an_isin_refused_to_two_securities_reaches_one_once_its_holder_stops_stating_it(database):
    policy = figi.load(database, [[holding("a", cusip=CUSIP, isin=ISIN), holding("b", cusip=figi.BROKEN),
                                   holding("c", cusip=figi.BOND)]])
    both = lambda revision: [holding("b", revision=revision, cusip=figi.BROKEN, isin=ISIN),
                             holding("c", revision=revision, cusip=figi.BOND, isin=ISIN)]
    masters.seed(database.application, both(2), policy)
    assert [body["identifiers"].get("isin") for body in figi.securities(database).values()].count(None) == 2
    masters.seed(database.application, [holding("a", revision=2, cusip=CUSIP)], policy)
    masters.seed(database.application, both(3), policy)
    held = [body["identifiers"].get("isin") for body in figi.securities(database).values()]
    assert held.count([ISIN]) == 1 and held.count(None) == 2
