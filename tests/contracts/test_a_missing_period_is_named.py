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


def test_a_hole_a_ticket_holds_is_named_with_it_and_others_are_not(tmp_path):
    stated = {**DAILY, "before": "ward/1", "known": [{"from": "20261124", "to": "20261125", "ticket": "ward/2"}]}
    assert missed(held(tmp_path, "ward/daily-20261130"), stated) == [
        ("before 20261124", "ward/1"), ("20261124", "ward/2"), ("20261125", "ward/2"), ("20261127", None)]


@pytest.mark.parametrize("stated", [{"folders": "daily-*", "every": "fortnight", "first": "20261124"}, {**DAILY, "first": "2026-11-24"},
                                    {**DAILY, "known": [{"from": "20261124", "to": "20261125"}]}, {**DAILY, "firts": "20261124"},
                                    {"folders": "daily-*", "every": "month", "first": "202611"}])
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

    jobs = [{"name": "ward", "deliveries": [{"capture": "ward/daily-20261130"}]}]
    hole = {"folders": "ward/daily-*", "period": "20261127"}
    monkeypatch.setattr(load_jobs, "missing_periods", lambda subpipelines, named: [hole])
    assert load_jobs.begin(jobs, tmp_path / "state") == 2
    assert "ward/daily-* 20261127" in capsys.readouterr().err and not (tmp_path / "state").exists()
    monkeypatch.setattr(load_jobs, "missing_periods", lambda subpipelines, named: [{**hole, "ticket": "ward/2"}])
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
