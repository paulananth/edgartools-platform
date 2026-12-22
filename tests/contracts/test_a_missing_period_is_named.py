"""Each captured family states the periods it should hold; a due period with no complete folder is named, and a load stops on
one no ticket holds. Invented captures on this disk."""
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills/data-operations/scripts"))
import capture_coverage as coverage  # noqa: E402
from tests.support.patching import checked  # noqa: E402

NOW = datetime(2026, 12, 1, 9, tzinfo=ZoneInfo("America/New_York"))  # a Tuesday: Monday's folder is due since 06:00


def held(root: Path, *folders: str) -> str:
    for folder in folders:
        (root / folder).mkdir(parents=True)
        (root / folder / "receipts.jsonl").write_text("")
    return str(root)


def missed(place: str, stated: dict, now: datetime = NOW) -> list[tuple[str, str | None]]:
    return [(each["period"], each.get("ticket")) for each in coverage.missing(place, {"ward": stated}, now)]


DAILY = {"folders": "daily-*", "every": "business day", "first": "20261124"}


def test_a_business_day_with_no_complete_folder_is_named_until_it_is_captured(tmp_path):
    place = held(tmp_path, "ward/daily-20261124", "ward/daily-20261125-2", "ward/daily-20261130")
    (tmp_path / "ward/daily-20261127").mkdir()  # no receipts: not captured. The 26th is Thanksgiving, 28 and 29 a weekend
    assert missed(place, DAILY) == [("20261127", None)]
    (tmp_path / "ward/daily-20261127/receipts.jsonl").write_text("")
    assert missed(place, DAILY) == []


def test_a_folder_the_load_leaves_out_holds_no_day(tmp_path):
    place = held(tmp_path, *(f"ward/daily-{day}" for day in ("20261124", "20261125", "20261127", "20261130")))
    assert missed(place, {**DAILY, "except": ["daily-20261130"]}) == [("20261130", None)]


def test_a_day_is_due_only_from_six_the_next_morning(tmp_path):
    place = held(tmp_path, "ward/daily-20261124", "ward/daily-20261125", "ward/daily-20261127")
    assert missed(place, DAILY, NOW.replace(hour=5)) == []
    assert missed(place, DAILY) == [("20261130", None)]


@pytest.mark.parametrize(("every", "first", "names", "expected"), [
    ("month", "202608", ["ward/monthly-202608", "ward/monthly-202610"], ["202609"]),
    ("quarter", "2025q4", ["ward/2025q4", "ward/quarterly-2026q2"], ["2026q1", "2026q3"])])
def test_a_month_or_a_quarter_is_due_its_days_after_it_ends(tmp_path, every, first, names, expected):
    stated = {"folders": "*", "every": every, "first": first, "due_days": 45}  # October ended 31 days ago, September 62
    assert [period for period, _ in missed(held(tmp_path, *names), stated)] == expected


def test_a_replacing_publication_is_missing_once_its_newest_is_too_old(tmp_path):
    place = held(tmp_path, "ward/daily-20261120-1600", "ward/daily-20261123-1600")
    assert missed(place, {"folders": "daily-*", "every": "newest", "due_days": 8}) == []
    assert missed(place, {"folders": "daily-*", "every": "newest", "due_days": 7}) == [("newest is 20261123", None)]


def test_a_ticket_holds_a_publication_too_old_only_until_its_last_day(tmp_path):
    place = held(tmp_path, "ward/daily-20261120-1600")
    stated = {"folders": "daily-*", "every": "newest", "due_days": 7,
              "known": [{"from": "20261121", "to": "20261124", "ticket": "ward/2"}]}  # on December 1, one of November 24 is due
    assert missed(place, stated) == [("newest is 20261120", "ward/2")]
    assert missed(place, stated, NOW.replace(day=2)) == [("newest is 20261120", None)]


def test_a_capture_that_ends_expects_nothing_after_its_last_period(tmp_path):
    assert missed(held(tmp_path, "ward/daily-20261124"), {**DAILY, "last": "20261125"}) == [("20261125", None)]


def test_one_capture_file_states_the_coverage_of_each_folder_it_writes(tmp_path):
    (tmp_path / "ward").mkdir()
    (tmp_path / "ward/capture.yaml").write_text("folder: [ward, bed]\ncoverage: {folders: 'daily-*', every: newest, due_days: 7}\n")
    assert sorted(coverage.families(tmp_path)) == ["bed", "ward"]


def test_a_hole_a_ticket_holds_is_named_with_it_and_others_are_not(tmp_path):
    stated = {**DAILY, "before": "ward/1", "known": [{"from": "20261124", "to": "20261125", "ticket": "ward/2"}]}
    assert missed(held(tmp_path, "ward/daily-20261130"), stated) == [
        ("before 20261124", "ward/1"), ("20261124", "ward/2"), ("20261125", "ward/2"), ("20261127", None)]


@pytest.mark.parametrize("stated", [{"folders": "daily-*", "every": "fortnight", "first": "20261124"}, {**DAILY, "first": "2026-11-24"},
                                    {**DAILY, "known": [{"from": "20261124", "to": "20261125"}]}, {**DAILY, "firts": "20261124"}, {**DAILY, "last": "202611"},
                                    {"folders": "daily-*", "every": "month", "first": "202611"},
                                    {**DAILY, "first": "20261131"}, {**DAILY, "known": [{"from": "20261124", "to": "20261199", "ticket": "ward/2"}]},
                                    {"folders": "*", "every": "month", "first": "202613", "due_days": 10},
                                    {"folders": "*", "every": "month", "first": "202611", "due_days": "10"},
                                    {"folders": "*", "every": "quarter", "first": "2026q1", "due_days": -1},
                                    {"folders": "daily-*", "every": "newest", "due_days": True}])
def test_a_coverage_no_period_can_be_computed_from_is_refused(stated):
    with pytest.raises(ValueError):
        coverage.checked(stated, "ward")


def test_every_captured_family_a_load_finds_by_pattern_states_its_coverage():
    from bezalel.rules import files

    root = files.sources_root()
    families = coverage.families(root)
    patterns = {entry["folders"] for path in root.glob("*/inputs.yaml") for entry in files.load(path)["inputs"].values() if "folders" in entry}
    dated = {pattern.split("/")[0] for pattern in patterns if not pattern.split("/")[1].startswith(("named-", "company-"))}
    assert dated and dated <= set(families)


def test_a_load_stops_on_a_period_no_ticket_holds_and_goes_on_past_a_known_one(tmp_path, monkeypatch, capsys):
    import load_jobs

    monkeypatch.setattr(load_jobs, "CAPTURES", str(tmp_path))
    jobs = [{"name": "ward", "source": "ward"}]
    hole = {"folders": "ward/daily-*", "period": "20261127"}
    checked(monkeypatch, load_jobs, "missing_periods", lambda subpipelines, named: [hole])
    assert load_jobs.begin(jobs, tmp_path / "state") == 2
    assert "ward/daily-* 20261127" in capsys.readouterr().err and not (tmp_path / "state").exists()
    checked(monkeypatch, load_jobs, "missing_periods", lambda subpipelines, named: [{**hole, "ticket": "ward/2"}])
    assert load_jobs.begin(jobs, tmp_path / "state") == 0
    assert "ward/2" in capsys.readouterr().out


def test_missing_periods_are_told_once_a_folder_pattern_and_ticket():
    days = [{"folders": "ward/daily-*", "period": f"202611{day:02}"} for day in range(1, 21)]
    held = {"folders": "ward/daily-*", "period": "before 20261101", "ticket": "ward/2"}
    assert coverage.told([held, *days[:2], *days[10:12]]) == [
        {"folders": "ward/daily-*", "ticket": "ward/2", "count": 1, "periods": "before 20261101"},
        {"folders": "ward/daily-*", "ticket": None, "count": 4, "periods": "20261101, 20261102, 20261111, 20261112"}]
    assert coverage.told(days)[0]["periods"] == "20 from 20261101 to 20261120"


def test_no_period_is_expected_whose_folder_every_load_leaves_out():
    """Such a period could never be held, so no load of its source could ever start."""
    import re

    from bezalel.rules import files

    never = []
    for family, stated in coverage.families(files.sources_root()).items():
        left_out = {named[0] for name in stated.get("except", ()) if (named := re.search(r"[0-9]{8}", name))}
        due = coverage.expected(stated, datetime(2026, 12, 20, 17, tzinfo=timezone.utc)) if stated["every"] == "business day" else ()
        never += [(family, period) for period in due if period in left_out
                  and not any(hole["from"] <= period <= hole["to"] for hole in stated.get("known", []))]
    assert never == []


def test_a_load_is_held_only_to_the_families_of_the_inputs_it_takes(tmp_path, monkeypatch):
    import load_jobs
    from bezalel.rules import files

    sources = tmp_path / "sources"
    for source, text in {"ward": "inputs:\n  ward: {folders: 'ward/daily-*'}\n  bed: {folders: 'bed/daily-*'}\n  picked: {folders: 'ward/picked-*'}\n"}.items():
        (sources / source).mkdir(parents=True)
        (sources / source / "inputs.yaml").write_text(text)
    for family in ("ward", "bed"):
        (sources / f"{family}-capture").mkdir()
        (sources / f"{family}-capture/capture.yaml").write_text(f"folder: {family}\ncoverage: {{folders: 'daily-*', every: newest, due_days: 7}}\n")
    checked(monkeypatch, files, "sources_root", lambda root=None: sources)
    monkeypatch.setattr(load_jobs, "CAPTURES", str(tmp_path / "captures"))
    jobs = [{"name": "one", "source": "ward", "input": "ward"}, {"name": "several", "source": "ward", "input": ["bed"]}, {"name": "all", "source": "ward"},
            {"name": "other", "source": "ward", "input": "picked"}]
    read = {name: sorted(each["folders"] for each in load_jobs.missing_periods(jobs, [name])) for name in ("one", "several", "all", "other")}
    assert read == {"one": ["ward/daily-*"], "several": ["bed/daily-*"], "all": ["bed/daily-*", "ward/daily-*"],
                    "other": []}  # it reads the ward's picked folders, never its daily ones


def test_a_long_history_is_read_side_by_side(monkeypatch):
    """Each folder's own reading waits until another's has begun: one after the other, the first would wait for good."""
    import threading

    import capture_folders

    together = threading.Barrier(2, timeout=5)

    class Place:
        def folders(self, parent):
            return ["daily-20261124", "daily-20261125"]

        def files(self, folder):
            together.wait()
            return {"receipts.jsonl"}

    checked(monkeypatch, capture_folders, "located", lambda captures: Place())
    assert capture_folders.complete("anywhere", "ward/daily-*") == ["ward/daily-20261124", "ward/daily-20261125"]
