"""Two Companies one record names become one when its source's quoted LEI and the names agree (ticket 33) under the
real rules, with invented records: Form ADV creates an adviser by its CRD, GLEIF creates the same company by its LEI."""

import json
from copy import deepcopy

import pytest

from bezalel.mastering import merge, steward
from bezalel.mdm.activation import Conflict, check_policy
from bezalel.mdm.evidence import assertion
from tests.storage_adapters.test_mastering import AS_OF, COMPANY, GLEIF, POLICY, SEC, live, opened

ADV, NPORT_REGISTRANT = "iapd.adv.filings.v2", "sec.nport.registrant.v3"
CUSTODIANS = "iapd.adv.custodians.v1"
LEI, OTHER_LEI = "ZZZZ00INVENTED000156", "ZZZZ00INVENTED000253"
NAME = "Invented Adviser, L.P."
REVIEW = "possible_same_master"
WORDS = {"actor": "Sam", "reason": "two different firms", "at": "2026-12-01T00:00:00+00:00"}


def company(source, key, name=NAME, references=None, revision=1, effective_at=None, **identifiers):
    return assertion(source_code=source, record_key=key, publication_key="invented", revision=revision, effective_at=effective_at,
                     kind="company", fields={"name": name}, identifiers=identifiers, cross_references=references)


def filing(key="f1", crd="117", lei=LEI, name="INVENTED ADVISER LP", **identifiers):
    return company(ADV, key, name, {"adv_lei": lei} if lei else None, crd=crd, **identifiers)


def gleif(lei=LEI, name=NAME):
    return company(GLEIF, lei, name, lei=lei)


def load(db, *records, settings=COMPANY):
    for each in records:
        merge.merge_file(db, settings, [each])


def registrant(lei=LEI, name=NAME, cik="0000000118"):
    """A registrant states its LEI as a quoted value: it sits on GLEIF's Company only when the names agree."""
    return company(NPORT_REGISTRANT, "n", name, {"nport_reg_lei": lei} if lei else None, cik=cik)


def open_reviews(db):
    return sorted(db.rows("select subject,reason from steward_review where open_review=1"))


def one(db, *records):
    return len({db.bound([r["subject"]])[r["subject"]] for r in records}) == 1


def test_the_two_become_one_whichever_arrives_first_or_together(database_factory):
    for files in ([[filing()], [gleif()]], [[gleif()], [filing()]], [[filing(), gleif()]]):
        with opened(database_factory) as db:
            for records in files:
                merge.merge_file(db, COMPANY, records)
            (golden,) = live(db).values()
            assert golden["identifiers"]["crd"] == ["117"] and golden["identifiers"]["lei"] == [LEI]
            (decision,) = [json.loads(b) for (b,) in db.rows("select body from match_decision where operation='merge'")]
            assert decision["rule_id"] == "iapd-adv-lei-and-name" and filing()["assertion_id"] in decision["evidence"]
            assert open_reviews(db) == []


def test_the_same_lei_under_another_name_goes_to_review_and_merges_nothing(database_factory):
    with opened(database_factory) as db:
        mine = filing(name="Invented Affiliate LLC")
        load(db, gleif(), mine)
        assert len(live(db)) == 2
        assert open_reviews(db) == [(mine["subject"], REVIEW)]


def test_a_review_closes_when_a_corrected_name_agrees(database_factory):
    with opened(database_factory) as db:
        load(db, gleif(), filing(name="Invented Affiliate LLC"))
        load(db, company(ADV, "f1", "INVENTED ADVISER LP", {"adv_lei": LEI}, revision=2, crd="117"))
        assert len(live(db)) == 1 and open_reviews(db) == []


def test_a_filing_whose_name_differs_needs_no_review_once_another_of_its_adviser_agrees(database_factory):
    for names in (("INVENTED ADVISER LP", "Invented Trade Name"), ("Invented Trade Name", "INVENTED ADVISER LP")):
        with opened(database_factory) as db:
            merge.merge_file(db, COMPANY, [gleif()])
            merge.merge_file(db, COMPANY, [filing(f"f{n}", name=name) for n, name in enumerate(names)])
            assert len(live(db)) == 1 and open_reviews(db) == []


def test_a_filing_dated_after_the_load_decides_nothing_yet(database_factory):
    with opened(database_factory) as db:
        load(db, gleif(), company(ADV, "f1", "INVENTED ADVISER LP", {"adv_lei": LEI}, effective_at="2027-01-31T00:00:00+00:00",
                                  crd="117"))
        assert len(live(db)) == 2 and open_reviews(db) == []


def test_two_ciks_never_merge(database_factory):
    """The GLEIF record sits on a Company with one CIK, the adviser has another."""
    with opened(database_factory) as db:
        mine = filing(cik="0000000119")
        load(db, registrant(), gleif(), mine)
        assert len(live(db)) == 2 and open_reviews(db) == [(mine["subject"], REVIEW)]


def test_another_lei_on_the_advisers_company_is_another_company(database_factory):
    with opened(database_factory) as db:
        load(db, gleif(OTHER_LEI), registrant(OTHER_LEI), filing(cik="0000000118"), gleif())
        assert len(live(db)) == 2 and open_reviews(db) == []


def test_an_lei_a_trust_filed_does_not_pull_the_adviser_into_the_trust(database_factory):
    """The trust states its adviser's LEI: the adviser and its GLEIF record are one Company, and the trust is another."""
    with opened(database_factory) as db:
        trust, mine = registrant(name="Invented Funds Trust"), filing()
        load(db, trust, gleif(), mine)
        assert one(db, mine, gleif()) and not one(db, trust, gleif())
        assert open_reviews(db) == [(trust["subject"], REVIEW)]


def test_the_second_adviser_quoting_one_lei_goes_to_review(database_factory):
    with opened(database_factory) as db:
        first, second = filing("f1", "117"), filing("f2", "118")
        merge.merge_file(db, COMPANY, [gleif()])
        merge.merge_file(db, COMPANY, [first, second])
        assert len(live(db)) == 2 and len(open_reviews(db)) == 1  # one Company never holds two CRDs


def test_a_cik_another_company_holds_goes_to_review_when_no_lei_settles_it(database_factory):
    with opened(database_factory) as db:
        sec, mine = company(SEC, "0000000118", cik="0000000118"), filing(lei=None, cik="0000000118")
        load(db, filing("f0", lei=None), sec, mine)
        assert len(live(db)) == 2 and one(db, filing("f0"), mine)
        assert open_reviews(db) == [(mine["subject"], REVIEW)]


def test_a_pair_a_steward_split_stays_split(database_factory):
    with opened(database_factory) as db:
        load(db, gleif(), filing())
        ((merge_id, _, _),) = db.merges()
        steward.split(db, lambda kind: COMPANY, merge_id=merge_id, confirm=True, **WORDS)
        assert len(live(db)) == 2
        load(db, filing("f2"))
        assert len(live(db)) == 2 and open_reviews(db) == []


def test_advisers_loaded_before_the_rule_become_one_when_read_again_and_a_third_read_changes_nothing(database_factory):
    before = {**POLICY, "automatic_rules": [r for r in POLICY["automatic_rules"] if r["rule_id"] != "iapd-adv-lei-and-name"]}
    earlier = merge.Settings(before, "invented-earlier-digest", "company", AS_OF)
    with opened(database_factory) as db:
        load(db, gleif(), filing(), settings=earlier)
        assert len(live(db)) == 2
        merge.merge_file(db, COMPANY, [filing()])
        settled = live(db)
        assert len(settled) == 1
        merge.merge_file(db, COMPANY, [filing()], again=True)
        assert live(db) == settled and len(db.merges()) == 1


def test_a_merge_reaches_the_live_company_whichever_side_an_earlier_merge_kept(database_factory):
    """GLEIF's Company is the older, so the adviser's became its alias; a later merge joins the Company, not the alias."""
    with opened(database_factory) as db:
        sec, second = company(SEC, "0000000118", cik="0000000118"), company(ADV, "f2", NAME, {"adv_lei": LEI}, cik="0000000118")
        load(db, gleif(), filing(), sec, second)
        assert one(db, gleif(), filing(), sec, second)
        (golden,) = live(db).values()
        assert golden["identifiers"]["cik"] == ["0000000118"] and golden["identifiers"]["lei"] == [LEI]


def test_an_lei_a_filing_no_longer_states_merges_nothing(database_factory):
    for references in ({"adv_lei": OTHER_LEI}, None):
        with opened(database_factory) as db:
            load(db, filing(), company(ADV, "f1", "INVENTED ADVISER LP", references, revision=2, crd="117"), gleif())
            assert len(live(db)) == 2 and open_reviews(db) == []


def test_a_split_returns_the_filings_that_came_after_the_merge_to_the_adviser(database_factory):
    with opened(database_factory) as db:
        load(db, gleif(), filing(), filing("f2"))
        ((merge_id, _, _),) = db.merges()
        steward.split(db, lambda kind: COMPANY, merge_id=merge_id, confirm=True, **WORDS)
        load(db, filing("f3"))
        assert one(db, filing(), filing("f2"), filing("f3")) and not one(db, gleif(), filing())
        assert len(live(db)) == 2 and open_reviews(db) == []


def test_a_review_closes_when_another_filing_of_the_adviser_makes_the_two_one(database_factory):
    """The first filing states no LEI and lists the CIK of the Company GLEIF's record sits on; the second states the LEI."""
    with opened(database_factory) as db:
        first = filing("f1", lei=None, cik="0000000118")
        load(db, filing("f0", lei=None), registrant(), gleif(), first)
        assert open_reviews(db) == [(first["subject"], REVIEW)]
        load(db, filing("f2"))
        assert one(db, gleif(), first) and open_reviews(db) == []


def test_an_adviser_whose_filings_state_two_leis_under_its_name_goes_to_review(database_factory):
    with opened(database_factory) as db:
        load(db, gleif(), gleif(OTHER_LEI))
        mine = [filing("f1"), filing("f2", lei=OTHER_LEI)]
        merge.merge_file(db, COMPANY, mine)
        assert len(live(db)) == 3
        assert open_reviews(db) == sorted((m["subject"], REVIEW) for m in mine)
        merge.merge_file(db, COMPANY, [gleif()], again=True)  # one of the two LEIs read alone settles nothing
        assert len(live(db)) == 3 and open_reviews(db) == sorted((m["subject"], REVIEW) for m in mine)


def test_a_cik_of_a_company_with_another_lei_needs_no_review(database_factory):
    with opened(database_factory) as db:
        other = registrant(OTHER_LEI, "Invented Other Inc.")
        load(db, gleif(), filing(), gleif(OTHER_LEI, "Invented Other Inc."), other, filing("f2", lei=None, cik="0000000118"))
        assert len(live(db)) == 2 and open_reviews(db) == []


def test_an_adviser_filing_on_a_company_of_another_name_goes_to_review(database_factory):
    with opened(database_factory) as db:
        trust = company("sec.company.v1", "s", "Invented Funds Trust", cik="0000000118")
        mine = filing(cik="0000000118")
        load(db, trust, gleif(), mine)
        assert one(db, trust, mine) and not one(db, gleif(), mine)
        assert open_reviews(db) == [(mine["subject"], REVIEW)]


def split_the_merge(db):
    """Split the merge the adviser's rule made."""
    (merge_id,) = [json.loads(body)["decision_id"] for (body,) in db.rows("select body from match_decision where operation='merge'")
                   if json.loads(body)["rule_id"] == "iapd-adv-lei-and-name"]
    steward.split(db, lambda kind: COMPANY, merge_id=merge_id, confirm=True, **WORDS)


@pytest.mark.parametrize("name", [f"Invented Adviser {n}, L.P." for n in range(6)])
def test_a_split_returns_a_record_revised_after_the_merge(database_factory, name):
    """Six names: which of a record's revisions a store reads first must not decide where it goes."""
    issuer = [company(GLEIF, LEI, name, revision=n, lei=LEI) for n in (1, 2)]
    adviser = [company(ADV, "f1", name, {"adv_lei": LEI}, revision=n, crd="117") for n in (1, 2)]
    for (first, _), (last, revised) in ((adviser, issuer), (issuer, adviser)):
        with opened(database_factory) as db:
            load(db, first, last, revised)
            split_the_merge(db)
            assert len(live(db)) == 2 and not one(db, first, last)
            assert len(db.rows("select distinct subject,entity_id from source_record")) == 2  # one master a record


def test_a_split_returns_a_later_filing_by_its_crd_and_leaves_the_cik_it_lists(database_factory):
    with opened(database_factory) as db:
        stated = registrant()
        load(db, stated, gleif(), filing(), filing("f2", cik="0000000118"))
        split_the_merge(db)
        load(db, filing("f3"))
        assert one(db, filing(), filing("f2"), filing("f3")) and one(db, stated, gleif())
        assert sorted(m["identifiers"].get("cik", []) for m in live(db).values()) == [[], ["0000000118"]]
        assert open_reviews(db) == []


def test_a_split_returns_the_company_record_that_joined_by_the_advisers_cik(database_factory):
    with opened(database_factory) as db:
        sec = company(SEC, "0000000118", cik="0000000118")
        load(db, gleif(), filing(cik="0000000118"), sec)
        split_the_merge(db)
        assert one(db, filing(), sec) and not one(db, gleif(), sec) and len(live(db)) == 2


def test_a_review_does_not_depend_on_which_filing_is_read_first(database_factory):
    """One filing states another LEI under a trade name; the other makes the adviser and its LEI's Company one."""
    for keys in (("f1", "f2"), ("f2", "f1"), ("f3", "f4"), ("f5", "f6")):
        with opened(database_factory) as db:
            load(db, gleif(), gleif(OTHER_LEI, "Invented Other Inc."))
            merge.merge_file(db, COMPANY, [filing(keys[0], lei=OTHER_LEI, name="Invented Trade Name"), filing(keys[1])])
            assert len(live(db)) == 2 and open_reviews(db) == [], keys


def test_a_record_that_stays_after_a_split_gives_way_on_the_returning_companys_lei(database_factory):
    """A custodian listed under the adviser's Company states GLEIF's LEI and a broker-dealer number another record that
    stays states too, so it stays, and the LEI stays with GLEIF's Company."""
    with opened(database_factory) as db:
        both = company(CUSTODIANS, "both", lei=LEI, bd_number="8-129")
        bare = company(CUSTODIANS, "bare", bd_number="8-129")
        load(db, filing(), gleif(), both, bare)
        split_the_merge(db)
        assert one(db, filing(), both, bare) and not one(db, gleif(), both)
        assert sorted(m["identifiers"].get("lei", []) for m in live(db).values()) == [[], [LEI]]


@pytest.mark.parametrize("identifier,contract", [("lei", {}), ("cik", {"claim": {"forward": 1, "reverse": None}})])
def test_a_rule_whose_identifier_its_source_does_not_issue_or_that_takes_several_values_is_refused(identifier, contract):
    """The adviser source does not issue an LEI, and an identifier a Company may hold several of does not say who it is."""
    policy = deepcopy(POLICY)
    check_policy(policy)
    company_kind = policy["kinds"]["company"]
    company_kind["identifiers"][identifier].update(contract)
    (rule,) = [r for r in company_kind["rules"] if r["rule_id"] == "iapd-adv-lei-and-name"]
    rule["identifier"] = identifier
    with pytest.raises(Conflict, match="names the identifier its source issues, one to a company"):
        check_policy(policy)
