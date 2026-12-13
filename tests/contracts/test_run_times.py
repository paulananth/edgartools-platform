"""A run's time is held in one form: UTC, written `+00:00`, whatever offset it was given in. The same instant is the same
input; a time that states no timezone is refused."""

import pytest

from bezalel.mdm.target_manifest import run_arguments


def test_one_instant_in_any_offset_is_one_fact():
    given = ["observed_at=2026-12-13T12:00:00-05:00", "observed_at=2026-12-13T17:00:00Z",
             "observed_at=2026-12-13T17:00:00+00:00"]
    assert {run_arguments([fact], [])[0]["observed_at"] for fact in given} == {"2026-12-13T17:00:00+00:00"}


def test_a_value_that_is_no_time_is_kept_as_given():
    given = ["period=2026-12-10", "capture_run=20261210T120000", "ticker=TSLA", "week=2026-W50", "count=3"]
    facts, _ = run_arguments(given, [])
    assert facts == {"period": "2026-12-10", "capture_run": "20261210T120000", "ticker": "TSLA", "week": "2026-W50",
                     "count": 3}


def test_a_time_without_a_timezone_is_refused():
    with pytest.raises(ValueError, match="timezone"):
        run_arguments(["observed_at=2026-12-13T12:00:00"], [])


def test_a_forced_load_reads_its_time_in_either_utc_spelling_alike(monkeypatch):
    import load_jobs

    def forced(at):
        monkeypatch.setenv(load_jobs.FORCE, at)
        args = load_jobs.arguments({"source": "s", "target": "t", "capture": "c", "capture_run": "r", "workers": 1,
                                    "bundles": 1, "minutes": 1, "position": 2})
        return args[args.index("--revision") + 1]

    assert forced("2026-12-13T17:00:00Z") == forced("2026-12-13T17:00:00+00:00")
