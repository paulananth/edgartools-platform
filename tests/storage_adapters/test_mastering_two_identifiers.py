"""A record whose two identifiers find two Companies, under the real rules. Invented records."""

from bezalel.mastering import merge
from bezalel.mdm.evidence import assertion
from tests.storage_adapters.test_mastering import COMPANY, live, opened, record

CUSTODIANS = "iapd.adv.custodians.v1"
LEI = "9999000000EXAMPLE016"  # invented; the check digits are valid
NUMBER = "8-129"


def two_companies(db):
    merge.merge_file(db, COMPANY, [record(CUSTODIANS, f"lei:{LEI}", "company", lei=LEI),
                                   record(CUSTODIANS, f"bd:{NUMBER}", "company", bd_number=NUMBER)])
    assert len(live(db)) == 2


def reasons(db, stated):
    db.commit()
    return db.rows("select reason from steward_review where subject=%s and open_review=1", [stated["subject"]])


def test_two_companies_holding_a_records_identifiers_send_it_to_review(database_factory):
    with opened(database_factory) as db:
        two_companies(db)
        both = record(CUSTODIANS, "both", "company", lei=LEI, bd_number=NUMBER)
        counts = merge.merge_file(db, COMPANY, [both])
        assert counts["conflicting_identifiers"] == 1 and len(live(db)) == 2
        assert reasons(db, both) == [("conflicting_identifiers",)]


def test_a_waiting_review_gives_way_to_the_reason_a_later_delivery_brings(database_factory):
    with opened(database_factory) as db:
        two_companies(db)
        bare = record(CUSTODIANS, "later", "company")
        merge.merge_file(db, COMPANY, [bare])
        assert reasons(db, bare) == [("binding_required",)]
        later = assertion(source_code=CUSTODIANS, record_key="later", publication_key="later", revision=2, effective_at=None,
                          kind="company", fields={"name": "INVENTED later"}, identifiers={"lei": LEI, "bd_number": NUMBER})
        merge.merge_file(db, COMPANY, [later])
        assert reasons(db, bare) == [("conflicting_identifiers",)]
