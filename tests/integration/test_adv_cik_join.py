"""Real PG16: a Form ADV adviser joins the SEC Company holding the CIK its filing lists (Item 1.D(3)).

The rule is the real policy's (iapd-adv-cik, on), on invented records through the Merge Stage:
- an adviser's filing joins the one Company holding its CIK, in either order of arrival;
- a record that carries CIKs two Companies hold goes to review and merges nothing (a Form ADV filing lends a CIK only
  when it lists one: test_iapd_adv_targets_postgres);
- a CIK no Company holds goes onto the adviser its CRD creates;
- a second pass changes nothing.
"""

from __future__ import annotations

import copy

from bezalel.rules import files
from tests.integration import test_mdm_postgres as core
from tests.integration.test_openfigi_security import bound
from tests.support import policy_layers
from tests.support import masters

FILINGS, COMPANIES, NCEN = "iapd.adv.filings.v2", "sec.company.v1", "sec.ncen.adviser.v2"
ADVISER_CIK, FUND_CIK, NEW_CIK = "0000900001", "0000900002", "0000900003"


def policy_body() -> dict:
    return copy.deepcopy(policy_layers.with_rules_on(files.policy(), "company", "iapd-adv-crd"))


def adviser(crd: str, *ciks: str) -> dict:
    return core.source(key=f"F{crd}", source_code=FILINGS, kind="company", fields={},
                       identifiers={"crd": crd, "cik": list(ciks)})


def company(cik: str) -> dict:
    return core.source(key=cik, source_code=COMPANIES, kind="company", fields={}, identifiers={"cik": cik})


def ncen_adviser(crd: str) -> dict:
    return core.source(key=f"N{crd}", source_code=NCEN, kind="company", fields={}, identifiers={"crd": crd})


def companies(database) -> int:
    return len([v for v in masters.bodies(database.application).values()
                if v["kind"] == "company" and v.get("status") != "alias"])


def load(database, batches):
    policy = policy_body()
    for records in batches:
        masters.seed(database.application, records, policy)
    return policy


def test_an_adviser_joins_the_company_holding_its_cik_whichever_arrives_first(database):
    load(database, [[company(ADVISER_CIK)], [adviser("100001", ADVISER_CIK)],
                    [adviser("100002", NEW_CIK)], [company(NEW_CIK)]])
    assert companies(database) == 2
    assert bound(database, FILINGS, "F100001") == bound(database, COMPANIES, ADVISER_CIK) is not None
    assert bound(database, FILINGS, "F100002") == bound(database, COMPANIES, NEW_CIK) is not None


def test_a_filing_listing_the_ciks_of_two_companies_goes_to_review_and_merges_nothing(database):
    load(database, [[company(ADVISER_CIK), company(FUND_CIK)], [adviser("100001", ADVISER_CIK, FUND_CIK)]])
    assert companies(database) == 2
    assert bound(database, FILINGS, "F100001") is None
    assert "conflicting_identifiers" in masters.reviews(database.application)


def test_a_second_pass_of_the_same_records_changes_nothing(database):
    records = [company(ADVISER_CIK), adviser("100001", ADVISER_CIK), adviser("100002", NEW_CIK)]
    policy = load(database, [records[:1], records[1:]])
    before = (companies(database), bound(database, FILINGS, "F100001"), bound(database, FILINGS, "F100002"))
    masters.seed(database.application, records, policy)
    assert (companies(database), bound(database, FILINGS, "F100001"), bound(database, FILINGS, "F100002")) == before
    assert before[0] == 2


def ciks_of(database, master) -> list:
    return sorted(masters.bodies(database.application)[master].get("identifiers", {}).get("cik") or [])


def crd_and_cik_two_companies(database):
    """The CRD names the Company N-CEN created, the CIK the Company SEC created."""
    load(database, [[ncen_adviser("100001"), company(ADVISER_CIK)], [adviser("100001", ADVISER_CIK)]])
    return bound(database, NCEN, "N100001"), bound(database, COMPANIES, ADVISER_CIK)


def test_a_filing_whose_crd_and_cik_name_two_companies_joins_the_one_its_crd_names_and_opens_no_review(database):
    by_crd, by_cik = crd_and_cik_two_companies(database)
    assert by_crd is not None and by_cik is not None and by_crd != by_cik
    assert bound(database, FILINGS, "F100001") == by_crd
    assert companies(database) == 2
    assert "conflicting_identifiers" not in masters.reviews(database.application)


def test_the_cik_a_filing_gave_way_on_stays_on_the_company_that_holds_it_and_never_goes_onto_the_crds(database):
    by_crd, by_cik = crd_and_cik_two_companies(database)
    assert ciks_of(database, by_cik) == [ADVISER_CIK]
    assert ciks_of(database, by_crd) == []


def test_a_filing_whose_crd_names_no_company_still_goes_to_review_when_its_ciks_name_two(database):
    load(database, [[company(ADVISER_CIK), company(FUND_CIK)], [adviser("100009", ADVISER_CIK, FUND_CIK)]])
    assert bound(database, FILINGS, "F100009") is None
    assert "conflicting_identifiers" in masters.reviews(database.application)


def test_a_filing_whose_crd_names_a_company_binds_by_it_when_its_ciks_name_two_others_and_withholds_both(database):
    load(database, [[ncen_adviser("100001"), company(ADVISER_CIK), company(FUND_CIK)], [adviser("100001", ADVISER_CIK, FUND_CIK)]])
    by_crd = bound(database, NCEN, "N100001")
    assert by_crd is not None and bound(database, FILINGS, "F100001") == by_crd
    assert companies(database) == 3 and "conflicting_identifiers" not in masters.reviews(database.application)
    assert ciks_of(database, by_crd) == []


def test_a_second_pass_of_a_filing_that_gave_way_on_its_cik_changes_nothing(database):
    records = [ncen_adviser("100001"), company(ADVISER_CIK), adviser("100001", ADVISER_CIK)]
    policy = load(database, [records[:2], records[2:]])
    before = (companies(database), bound(database, FILINGS, "F100001"), ciks_of(database, bound(database, NCEN, "N100001")))
    masters.seed(database.application, records, policy)
    assert (companies(database), bound(database, FILINGS, "F100001"), ciks_of(database, bound(database, NCEN, "N100001"))) == before
    assert before[0] == 2 and before[2] == []


def test_an_adviser_held_for_two_ciks_is_accepted_once_its_filing_lends_none(database):
    policy = load(database, [[adviser("100001", NEW_CIK, FUND_CIK)]])
    (held,) = [v for v in masters.bodies(database.application).values() if v["kind"] == "company"]
    assert held["status"] == "review"
    again = core.source(key="F100001", revision=2, source_code=FILINGS, kind="company", fields={}, identifiers={"crd": "100001"})
    masters.seed(database.application, [again], policy)  # the same filing under the rule that it lends none: a higher revision
    (master,) = [v for v in masters.bodies(database.application).values() if v["kind"] == "company"]
    assert (master["status"], master.get("identifiers", {}).get("cik")) == ("accepted", None)
