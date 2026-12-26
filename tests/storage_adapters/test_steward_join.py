"""A steward joins two golden records that are one thing: the older survives, and `steward split` undoes it. Invented."""

from bezalel.mastering import merge, reads, steward
from tests.storage_adapters.test_mastering import COMPANY, FIGI, SEC, SECURITY, live, opened, record
from tests.support.masters import figi

WORDS = {"actor": "Sam", "reason": "one issue written twice", "at": "2026-12-01T00:00:00+00:00"}
SETTINGS = lambda kind: {"security": SECURITY, "company": COMPANY}[kind]  # noqa: E731


def two_securities(db):
    first, second = record(FIGI, "a", "security", figi=figi("00TSTX01")), record(FIGI, "b", "security", figi=figi("00TSTX02"))
    merge.merge_file(db, SECURITY, [first])
    merge.merge_file(db, SECURITY, [second])
    held = db.bound([first["subject"], second["subject"]])
    return held[first["subject"]], held[second["subject"]], (first, second)


def test_a_preview_writes_nothing_and_a_confirmed_join_leaves_the_older_master(database_factory):
    with opened(database_factory) as db:
        older, younger, records = two_securities(db)
        shown = steward.join(db, SETTINGS, pairs=[(younger, older)], **WORDS)
        assert shown == {"pairs": 1, "joined": 1, "refused": {}, "written": False}
        assert len(live(db)) == 2
        done = steward.join(db, SETTINGS, pairs=[(younger, older)], confirm=True, **WORDS)
        assert done == {"pairs": 1, "joined": 1, "refused": {}, "written": True}
        assert list(live(db)) == [older]
        assert set(db.bound([r["subject"] for r in records]).values()) == {older}


def test_a_second_run_joins_nothing_and_a_split_undoes_the_join_for_good(database_factory):
    with opened(database_factory) as db:
        older, younger, _ = two_securities(db)
        steward.join(db, SETTINGS, pairs=[(older, younger)], confirm=True, **WORDS)
        again = steward.join(db, SETTINGS, pairs=[(older, younger)], confirm=True, **WORDS)
        assert again["joined"] == 0 and again["refused"] == {"already one": 1}
        ((merge_id, _, _),) = db.merges()
        steward.split(db, SETTINGS, merge_id=merge_id, actor="Sam", reason="two issues", at="2026-12-02T00:00:00+00:00",
                      confirm=True)
        assert len(live(db)) == 2
        refused = steward.join(db, SETTINGS, pairs=[(older, younger)], confirm=True, **WORDS)
        assert refused["refused"] == {"a steward split or excluded this pair": 1}
        assert len(live(db)) == 2


def test_two_entity_types_two_cik_values_and_an_unknown_master_are_refused(database_factory):
    with opened(database_factory) as db:
        older, _, _ = two_securities(db)
        companies = [record(SEC, "x", cik="0000000111"), record(SEC, "y", cik="0000000222")]
        for one in companies:
            merge.merge_file(db, COMPANY, [one])
        left, right = (db.bound([one["subject"]])[one["subject"]] for one in companies)
        before = len(live(db))
        report = steward.join(db, SETTINGS, confirm=True,
                              pairs=[(older, left), (left, right), (older, "00000000-0000-0000-0000-000000000000")], **WORDS)
        assert report["joined"] == 0 and len(live(db)) == before
        assert report["refused"] == {"different entity types": 1, "two values of cik": 1, "no such master": 1}


def test_a_preview_counts_a_second_pair_of_a_taken_in_master_as_the_write_does(database_factory):
    with opened(database_factory) as db:
        older, younger, _ = two_securities(db)
        third = record(FIGI, "c", "security", figi=figi("00TSTX03"))
        merge.merge_file(db, SECURITY, [third])
        newest = db.bound([third["subject"]])[third["subject"]]
        pairs = [(newest, older), (newest, younger)]  # the first takes `newest` in; the second names it again
        shown = steward.join(db, SETTINGS, pairs=pairs, **WORDS)
        done = steward.join(db, SETTINGS, pairs=pairs, confirm=True, **WORDS)
        assert (shown["joined"], shown["refused"]) == (done["joined"], done["refused"]) == (2, {})
        assert list(live(db)) == [older]


def test_every_record_of_a_master_holding_one_of_a_source_is_read(database_factory):
    with opened(database_factory) as db:
        older, younger, records = two_securities(db)
        steward.join(db, SETTINGS, pairs=[(older, younger)], confirm=True, **WORDS)
        held = reads.held_by(db, FIGI)
        assert list(held) == [older] and len(held[older]) == len(records)
