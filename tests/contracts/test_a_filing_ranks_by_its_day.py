"""An older day's filings captured late do not outrank the newer ones the store holds, and no two days share a rank."""
import json

import pytest

import load_jobs

STORED = 2026120519584200003  # a day captured in time, loaded with the rank its capture stated
LATE = 2026122103295400000  # two late captures that started in the same second


@pytest.fixture
def revisions(tmp_path, monkeypatch):
    for name, stated in {"daily-20261204": STORED, "daily-20260409": LATE, "daily-20260709": LATE, "daily-20260709-2": LATE + 7}.items():
        folder = tmp_path / "a.source" / name
        folder.mkdir(parents=True)
        (folder / "delivery.json").write_text(json.dumps({"facts": {}, "revision": stated}))
        (folder / "receipts.jsonl").write_text("")
    monkeypatch.setattr(load_jobs, "CAPTURES", str(tmp_path))
    load_jobs.found.cache_clear()
    yield lambda **entry: {name: held["revision"] for name, held in
                           load_jobs.held_deliveries({"name": "holdings"}, "daily", {"folders": "a.source/daily-*", **entry})}
    load_jobs.found.cache_clear()


def test_a_day_captured_late_ranks_by_its_day_below_the_newer_day_the_store_holds(revisions):
    ranks = revisions(day_ranks_from=2026120600000000000)
    assert sorted(ranks, key=ranks.get) == ["daily-20260409", "daily-20260709", "daily-20260709-2", "daily-20261204"]
    assert len(set(ranks.values())) == 4 and ranks["daily-20261204"] == STORED


def test_a_floor_never_lifts_a_day_that_ranks_by_its_day(revisions):
    """A floor would give every older day one rank."""
    ranks = revisions(day_ranks_from=2026120600000000000, revision=2026120201265300001)
    assert len(set(ranks.values())) == 4 and ranks["daily-20260409"] < ranks["daily-20260709"] < STORED


def test_a_source_that_states_no_day_rank_keeps_what_its_captures_state(revisions):
    assert revisions()["daily-20260409"] == LATE


def test_a_folder_with_no_day_in_its_name_is_refused(revisions, tmp_path):
    (tmp_path / "a.source/daily-20260409").rename(tmp_path / "a.source/daily-spring")
    with pytest.raises(ValueError, match="daily-spring"):
        revisions(day_ranks_from=2026120600000000000)
