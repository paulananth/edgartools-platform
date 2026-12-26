"""A load is refused before it writes anything when an older quarter or month would rank above a newer one and replace its values."""
from datetime import datetime, timezone
from pathlib import Path

import capture_folders
import load_jobs
import pytest

ROOT = Path(__file__).resolve().parents[2]
EARLY, LATE = 2026122110000000000, 2026122110010000000


def problems(*deliveries):
    return load_jobs.out_of_order([{"name": "funds", "source": "a.source",
                                    "deliveries": [{"delivery": name, **({} if rank is None else {"revision": rank})} for name, rank in deliveries]}])


@pytest.mark.parametrize("older, newer", [("quarterly-2026q1", "2026q2"), ("monthly-202606", "monthly-202607"), ("first-2026-03", "monthly-202604"),
                                          ("2025q4", "2026q1")])
@pytest.mark.parametrize("newer_rank", [None, 2, EARLY])
def test_a_newer_period_that_does_not_rank_above_the_older_is_named(older, newer, newer_rank):
    found, = problems((newer, newer_rank), (older, EARLY))
    assert found.startswith(f"a.source: {newer} would rank below {older}")


@pytest.mark.parametrize("listed", [("2026q2", "quarterly-2026q2"), ("quarterly-2026q2", "2026q2")])
def test_each_delivery_of_a_period_ranks_above_every_older_one_however_they_are_listed(listed):
    ranks = {"2026q2": EARLY, "quarterly-2026q2": LATE + 1}
    found, = problems(("2026q1", LATE), *((name, ranks[name]) for name in listed))
    assert found.startswith("a.source: 2026q2 would rank below 2026q1")


@pytest.mark.parametrize("deliveries", [
    [("2026q2", LATE), ("quarterly-2026q1", EARLY)],  # captured in any order, ranked in their own
    [("2026q1", None), ("2026q2", None)],             # each takes its own file's date
    [("2026q1", None), ("quarterly-2026q2", EARLY)],  # a file's date is below every capture's rank
    [("monthly-202606", LATE), ("daily-2026-07-02", EARLY)],
    [("daily-20260709", LATE), ("daily-20260710", EARLY)],  # a day's file holds its subject as captured
])
def test_periods_in_their_own_order_pass(deliveries):
    assert problems(*deliveries) == []


@pytest.mark.parametrize("source", ["sec.nport.fund", "sec.nport.registrant"])
def test_the_fund_quarters_captured_together_keep_the_order_of_their_quarters(tmp_path, monkeypatch, source):
    for quarter, rank in {"2026q1": 2026122115533700005, "2026q3": 2026122115535700000}.items():
        capture_folders.write(tmp_path, f"sec.nport-datasets/quarterly-{quarter}", [("invented.zip", b"PK")], {"facts": {}, "revision": rank})
    monkeypatch.setattr(load_jobs, "CAPTURES", str(tmp_path))
    load_jobs.found.cache_clear()
    load = {"name": "funds", "source": source, "target": "mastering", "capture_run": "invented", "minutes": 1}
    resolved = load_jobs.resolve_input(load, ROOT / "arks/finance/sources")
    load_jobs.found.cache_clear()
    assert len(resolved["deliveries"]) == 3
    assert load_jobs.out_of_order([resolved]) == []


def test_a_forced_load_keeps_the_order_of_the_periods_however_they_are_listed(tmp_path, monkeypatch):
    for quarter, rank in {"2026q1": 2026122115533700005, "2026q3": 2026122115535700000}.items():
        capture_folders.write(tmp_path, f"sec.nport-datasets/quarterly-{quarter}", [("invented.zip", b"PK")], {"facts": {}, "revision": rank})
    jobs = tmp_path / "load-jobs.yaml"
    part = "source: sec.nport.fund, target: mastering, minutes: 1, workers: 1, bundles: 1"
    jobs.write_text("version: 1\ncapture_label: invented\nsubpipelines:\n"
                    f"- {{name: newest-quarter, input: 2026q2, {part}}}\n- {{name: other-quarters, input: quarterly, {part}}}\n")
    monkeypatch.setattr(load_jobs, "CAPTURES", str(tmp_path))
    monkeypatch.setenv(load_jobs.FORCE, "2026-12-26T17:00:00Z")
    load_jobs.found.cache_clear()
    forced = {}
    for subpipeline in load_jobs.load_jobs(jobs, ROOT / "arks/finance/sources"):
        for one in load_jobs.loads(subpipeline):
            args = load_jobs.arguments(one)
            forced[one["delivery"]] = int(args[args.index("--revision") + 1])
    load_jobs.found.cache_clear()
    assert sorted(forced, key=forced.get) == ["quarterly-2026q1", "2026q2", "quarterly-2026q3"]


def test_a_forced_load_keeps_every_bundle_of_an_older_delivery_below_the_newer_one(tmp_path, monkeypatch):
    for day, rank in {"daily-20260101": 2026010100000000000, "daily-20260102": 2026010200000000000}.items():
        documents = [(f"invented/submissions/sec/cik={number}/main/CIK{number:010}.json", b"{}") for number in range(600)]  # invented, two bundles of 512
        capture_folders.write(tmp_path, f"sec.submissions.company/{day}", documents, {"facts": {}, "revision": rank})
    jobs = tmp_path / "load-jobs.yaml"
    jobs.write_text("version: 1\ncapture_label: invented\nsubpipelines:\n"
                    "- {name: days, input: daily, source: sec.company, target: mastering, minutes: 1, workers: 1, bundles: 1}\n")
    monkeypatch.setattr(load_jobs, "CAPTURES", str(tmp_path))
    monkeypatch.setenv(load_jobs.FORCE, "2026-12-26T17:00:00Z")
    published = {}
    load_jobs.found.cache_clear()
    for one in load_jobs.loads(load_jobs.load_jobs(jobs, ROOT / "arks/finance/sources")[0]):
        args = load_jobs.arguments(one)
        first, step = int(args[args.index("--revision") + 1]), int(args[args.index("--bundle-step") + 1])
        published[one["delivery"]] = [first, first + step]
    load_jobs.found.cache_clear()
    assert max(published["daily-20260101"]) < min(published["daily-20260102"])
    later_capture = capture_folders.revision(datetime(2026, 12, 26, 17, 0, 1, tzinfo=timezone.utc))
    assert max(published["daily-20260102"]) < later_capture


def test_a_delivery_the_captures_place_does_not_hold_does_not_stop_a_forced_load(tmp_path, monkeypatch):
    from bezalel.mdm import raw_capture

    def missing(capture):  # as S3 answers: no FileNotFoundError
        raise ValueError("no such object")

    monkeypatch.setattr(raw_capture, "receipts", missing)
    jobs = tmp_path / "load-jobs.yaml"
    jobs.write_text("version: 1\ncapture_label: invented\nsubpipelines:\n"
                    "- {name: one, input: all-76230, source: sec.company, target: mastering, minutes: 1, workers: 1, bundles: 1}\n")
    monkeypatch.setattr(load_jobs, "CAPTURES", str(tmp_path))
    monkeypatch.setenv(load_jobs.FORCE, "2026-12-27T17:00:00Z")
    subpipeline, = load_jobs.load_jobs(jobs, ROOT / "arks/finance/sources")
    assert [delivery["position"] for delivery in subpipeline["deliveries"]] == [0]
