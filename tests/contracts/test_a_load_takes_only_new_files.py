"""A load takes only new files: one its source's target has processed is skipped whatever rules it was read under, and a
forced run alone reads it again. Invented files only."""

import pytest

from bezalel.change_journal import envelope
from bezalel.mdm import changed_files
from tests.support.memory_journal import MemoryJournal

OLD, NOW = "a" * 64, "b" * 64
ONE, TWO = ("day/1.json", "1" * 64), ("day/2.json", "2" * 64)
RUNS = {"visits": "00000000-0000-0000-0000-000000000001", "people": "00000000-0000-0000-0000-000000000002"}


@pytest.fixture
def loaded():
    """A journal and the function that records a file as a target processed it."""
    ledger = MemoryJournal()

    def record(target, processing, pair, source="clinic"):
        ledger.append(envelope(
            producer=changed_files.PRODUCER, event_key=changed_files.event_key(source, processing, *pair),
            run_id=RUNS[target], source=source, feed="visits", event_type=changed_files.EVENT_TYPE,
            occurred_at="2026-12-01T00:00:00+00:00", evidence=[{"uri": "file:///captured", "sha256": pair[1]}]))
    ledger.record = record
    return ledger


def chosen(ledger, files, *, force=False, held=RUNS):
    names = {run: target for target, run in held.items()}
    return changed_files.select("clinic", "visits", NOW, files, force=force, ledger=ledger,
                                targets_of=lambda runs: {run: names[run] for run in runs if run in names})


def test_a_file_loaded_under_earlier_rules_is_skipped_and_a_new_one_is_taken(loaded):
    loaded.record("visits", OLD, ONE)
    assert chosen(loaded, [ONE, TWO]) == ["day/2.json"]


def test_a_file_only_another_target_loaded_is_taken(loaded):
    loaded.record("people", OLD, ONE)
    assert chosen(loaded, [ONE]) == ["day/1.json"]


def test_a_file_whose_content_changed_is_taken(loaded):
    loaded.record("visits", OLD, ONE)
    assert chosen(loaded, [("day/1.json", "9" * 64)]) == ["day/1.json"]


def test_a_file_another_source_loaded_is_taken(loaded):
    loaded.record("visits", OLD, ONE, source="clinic.other")
    assert chosen(loaded, [ONE]) == ["day/1.json"]


def test_a_forced_run_takes_every_file(loaded):
    loaded.record("visits", NOW, ONE)
    loaded.record("visits", OLD, TWO)
    assert chosen(loaded, [ONE, TWO], force=True) == ["day/1.json", "day/2.json"]


def test_a_file_whose_run_bookkeeping_does_not_hold_is_taken(loaded):
    loaded.record("visits", OLD, ONE)
    assert chosen(loaded, [ONE], held={}) == ["day/1.json"]


def test_no_two_targets_of_a_source_take_the_same_steps():
    """A file is skipped by its fingerprint, which does not name the target: two targets that share one would skip each other's files."""
    from bezalel.rules import files

    shared, seen = [], 0
    for folder in sorted(path.parent for path in files.sources_root().glob("*/source.yaml")):
        found = {}
        for name, target in ((files.source(folder.name).get("bookkeeping") or {}).get("targets") or {}).items():
            seen += 1
            steps = [changed_files._step(step) for step in target.get("steps", ())
                     if step["operation"] not in changed_files.WRITES_NO_ROW_OF_A_FILE]
            if (other := found.setdefault(repr(steps), name)) != name:
                shared.append((folder.name, other, name))
    assert seen > 100  # the assembled sources were read
    assert shared == []
