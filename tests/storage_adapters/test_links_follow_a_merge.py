"""A relationship no source dates starts when the platform first saw it, whatever merges, splits or later files follow."""
import pytest

from bezalel.mastering import links, merge, steward
from bezalel.mdm.evidence import assertion, subject_key
from tests.storage_adapters.test_mastering import AS_OF, COMPANY, FIGI, POLICY, SECURITY, opened, record
from tests.support.masters import figi

CUSTODIAN = "iapd.adv.custodians.v1"
FIRST, LATER, LAST = "2026-02-01T00:00:00+00:00", "2026-03-01T00:00:00+00:00", "2026-04-01T00:00:00+00:00"
A, B = figi("00TSTX01"), figi("00TSTX02")
WORDS = {"actor": "Sam", "reason": "two different issuers", "at": "2026-12-01T00:00:00+00:00"}


def share(key, value, start, revision=1, **link):
    """A Security that states its issuer, seen on `start`."""
    stated = {"type": "ISSUED_BY", "target_subject": subject_key(CUSTODIAN, "issuer"), "scope": "invented", "valid_from": start,
              "valid_to": None, "valid_from_basis": "observed", "properties": {}, **link}
    return assertion(source_code=FIGI, record_key=key, publication_key=f"p{revision}", revision=revision, effective_at=start,
                     kind="security", fields={"name": "INVENTED SHARE"}, identifiers={"figi": value}, relationships=[stated])


def starts(db):
    """Each relationship's source master and start, built with nothing kept from an earlier build."""
    return {(row["source_master_id"], row["valid_from"])
            for row in links.rows_of(links.calculate(db, POLICY, AS_OF)[0])["relationship"]}


@pytest.fixture
def store(database_factory):
    with opened(database_factory) as db:
        merge.merge_file(db, COMPANY, [record(CUSTODIAN, "issuer", lei="ZZZZ00INVENTED000156"),
                                       record(CUSTODIAN, "another", lei="ZZZZ00INVENTED000253")])
        yield db


def load(db, *records):
    for one in records:
        merge.merge_file(db, SECURITY, [one])


def test_a_later_file_moves_no_start(store):
    load(store, share("one", A, FIRST), share("one", A, LATER, 2), share("one", A, LAST, 3))
    ((_, start),) = starts(store)
    assert start == FIRST


def test_an_older_file_loaded_last_gives_its_start(store):
    load(store, share("one", A, LATER, 2), share("one", A, FIRST, 1))
    ((_, start),) = starts(store)
    assert start == FIRST


def test_a_start_survives_a_merge_and_the_split_that_undoes_it(store):
    load(store, record(FIGI, "older", "security", figi=A), share("younger", B, FIRST), share("younger", B, LATER, 2),
         record(FIGI, "both", "security", figi=[A, B]))
    ((merge_id, keep, gone),) = store.merges()
    assert starts(store) == {(keep, FIRST)}
    steward.split(store, lambda kind: SECURITY, merge_id=merge_id, confirm=True, **WORDS)
    assert starts(store) == {(gone, FIRST)}


def test_two_relationships_that_become_one_start_at_the_earlier_and_part_again_after_a_split(store):
    load(store, share("older", A, LATER), share("younger", B, FIRST), share("younger", B, LAST, 2),
         record(FIGI, "both", "security", figi=[A, B]))
    ((merge_id, keep, gone),) = store.merges()
    assert starts(store) == {(keep, FIRST)}
    steward.split(store, lambda kind: SECURITY, merge_id=merge_id, confirm=True, **WORDS)
    assert starts(store) == {(keep, LATER), (gone, FIRST)}


def test_a_relationship_that_stopped_and_came_back_starts_when_it_came_back(store):
    elsewhere = {"target_subject": subject_key(CUSTODIAN, "another")}
    load(store, share("one", A, FIRST), share("one", A, LATER, 2, **elsewhere), share("one", A, LAST, 3))
    ((_, start),) = starts(store)
    assert start == LAST


def owner(seen, revision, **link):
    """A Company that states a link to another, in a record seen on `seen`."""
    return assertion(source_code=CUSTODIAN, record_key="owner", publication_key=f"p{revision}", revision=revision, effective_at=seen,
                     kind="company", fields={"name": "INVENTED OWNER"}, identifiers={"lei": "529900T8BM49AURSDO55"},
                     relationships=[{"target_subject": subject_key(CUSTODIAN, "issuer"), "scope": "invented", "properties": {}, **link}])


def periods(db, *records):
    for one in records:
        merge.merge_file(db, COMPANY, [one])
    return [(row["capacity"], row["valid_from"], row["valid_from_basis"], row["valid_to"])
            for row in links.rows_of(links.calculate(db, POLICY, AS_OF)[0])["relationship"]]


def test_a_start_the_source_states_is_the_one_it_states_last(store):
    stated = {"type": "IS_SUBSIDIARY_OF", "valid_from_basis": "stated", "valid_to": None}
    assert periods(store, owner(FIRST, 1, valid_from=FIRST, **stated), owner(LAST, 2, valid_from=LATER, **stated)) == [
        (None, LATER, "stated", None)]


def test_a_link_with_no_start_begins_when_a_record_first_stated_it(store):
    assert periods(store, owner(FIRST, 1, type="RELATED_PERSON"), owner(LATER, 2, type="RELATED_PERSON")) == [
        (None, FIRST, "observed", None)]


def test_a_role_seen_twice_starts_when_it_was_first_seen(store):
    """A role is stated as a day it was seen on: two sightings are one period."""
    role = {"type": "BENEFICIAL_OWNER_OF", "capacity": "ten_percent_owner", "held": True}
    assert periods(store, owner(FIRST, 1, on=FIRST, **role), owner(LATER, 2, on=LATER, **role)) == [
        ("ten_percent_owner", FIRST, "observed", None)]


def test_a_role_given_up_ends_and_is_not_seen_again_from_its_first_day(store):
    role = {"type": "BENEFICIAL_OWNER_OF", "capacity": "ten_percent_owner"}
    assert periods(store, owner(FIRST, 1, on=FIRST, held=True, **role), owner(LATER, 2, on=LATER, held=False, **role),
                   owner(LAST, 3, on=LAST, held=True, **role)) == [("ten_percent_owner", LAST, "observed", None)]
