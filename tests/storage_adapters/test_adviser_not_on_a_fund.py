"""A Form ADV's listed CIK never joins the adviser to a registered fund's Company under another name (the rule's `name_guard`),
under the real rules with invented records. The fund's records arrive first, as the load order gives them."""

from copy import deepcopy

import pytest

from bezalel.mastering import merge
from bezalel.mdm.activation import Conflict, check_policy
from tests.storage_adapters.test_mastering import COMPANY, POLICY, SEC, live, opened
from tests.storage_adapters.test_quoted_identifier_merge import REVIEW, company, filing, gleif, load, one, open_reviews

FUNDS = ("sec.nport.registrant.v3", "sec.ncen.registrant.v1")
TRUST, CIK = "Invented Series Trust", "0000000117"


def adviser(key="f1", name="INVENTED ADVISER LP", crd="117"):
    return filing(key, crd=crd, lei=None, name=name, cik=CIK)


@pytest.mark.parametrize("fund", FUNDS)
def test_an_adviser_listing_its_trusts_cik_gets_its_own_company_and_goes_to_review(database_factory, fund):
    with opened(database_factory) as db:
        trust = [company(SEC, "sec", TRUST, cik=CIK), company(fund, "fund", TRUST, cik=CIK)]
        mine, later = adviser(), adviser("f2")
        load(db, *trust, mine, later)
        assert one(db, *trust) and one(db, mine, later) and not one(db, mine, *trust)
        assert sorted(m["identifiers"].get("cik", []) for m in live(db).values()) == [[], [CIK]]
        assert open_reviews(db) == sorted((each["subject"], REVIEW) for each in (mine, later))  # each filing lists it
        load(db, mine)
        assert len(live(db)) == 2


def test_an_adviser_whose_stated_lei_settles_it_stays_off_its_trust(database_factory):
    with opened(database_factory) as db:
        trust = company(FUNDS[0], "fund", TRUST, cik=CIK)
        firm, mine = gleif(), filing(cik=CIK)
        load(db, trust, firm)
        load(db, mine)
        assert one(db, mine, firm) and not one(db, mine, trust)


@pytest.mark.parametrize("held", [
    pytest.param([company(FUNDS[0], "fund", "Invented Adviser, LP", cik=CIK)], id="a fund under the adviser's name"),
    pytest.param([company(SEC, "sec", "Another Spelling Group", cik=CIK)], id="no fund, another name"),
])
def test_every_other_company_holding_the_cik_is_joined(database_factory, held):
    with opened(database_factory) as db:
        mine = adviser()
        load(db, *held, mine)
        assert len(live(db)) == 1 and one(db, mine, *held)


@pytest.mark.parametrize("guard", [{}, {"sources": [], "key": "normalize_text@legal-form-kept-v1"},
                                   {"sources": list(FUNDS), "key": "no_such@1"},
                                   {"sources": ["sec.nport.registrant.v0"], "key": "normalize_text@legal-form-kept-v1"}])
def test_a_guard_naming_no_source_or_no_name_normalizer_is_refused(guard):
    policy = deepcopy(POLICY)
    (rule,) = [r for r in policy["kinds"]["company"]["rules"] if r["rule_id"] == "iapd-adv-cik"]
    rule["name_guard"] = guard
    with pytest.raises(Conflict, match="name_guard"):
        check_policy(policy)
