"""A day's capture asks again at its end for a filing the provider's server failed on, and counts one the provider does not have."""
import importlib.util
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from bezalel.workers.provider_transport import Unanswered
from tests.support.patching import checked

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("sec_daily_capture", ROOT / "scripts/ops/sec_daily_capture.py")
daily = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = daily
spec.loader.exec_module(daily)

DAY, NOW = date(2026, 2, 3), datetime(2026, 2, 4, 12, tzinfo=timezone.utc)
NAMES = [f"0009000001-26-{n:06d}" for n in range(1, 9)]
INDEX = ("Form Type   Company Name                                                  CIK         Date Filed  File Name\n" + "-" * 140 + "\n"
         + "".join(f"{'4':<12}{'INVENTED ISSUER':<62}{9000001:<12}20260203    edgar/data/9000001/{name}.txt\n" for name in NAMES))


def day_of(tmp_path, monkeypatch, answers):
    """One day's insider capture: what it counted, the filings it holds, and the filings it asked for in turn. `answers` gives a
    filing's answers in turn, the last from then on: bytes, None for a file the provider does not have, or a failed status."""
    asked, left = [], {name: list(given) for name, given in answers.items()}

    def get(url):
        if "form.20260203.idx" in url:
            return INDEX.encode()
        name = url.rpartition("/")[2].removesuffix(".txt")
        asked.append(name)
        given = left.get(name, [b"<filing/>"])
        answer = given.pop(0) if len(given) > 1 else given[0]
        if isinstance(answer, int):
            raise Unanswered(f"Provider answered {answer}", answer)
        return answer

    checked(monkeypatch, daily, "next_folder", lambda captures, source, day: "family/daily-20260203")
    checked(monkeypatch, daily, "unreadable", lambda source, captures, folder: {})
    try:
        done, = daily.capture(str(tmp_path), [DAY], get, lambda: NOW, source="sec.ownership")
    except Unanswered:
        return None, None, asked
    rows = (tmp_path / "family/daily-20260203/receipts.jsonl").read_text().splitlines()
    return done, sorted(Path(json.loads(row)["key"]).stem for row in rows if "form." not in row), asked


def test_each_filing_the_server_failed_on_is_asked_again_after_the_others(tmp_path, monkeypatch):
    stuck = [NAMES[1], NAMES[3], NAMES[6]]
    done, held, asked = day_of(tmp_path, monkeypatch, {name: [504, b"<filing/>"] for name in stuck})
    assert held == NAMES
    assert asked == [*NAMES, *stuck]
    assert done["missing"] == 0


def test_a_filing_the_server_still_fails_on_leaves_the_day_incomplete(tmp_path, monkeypatch):
    done, _, asked = day_of(tmp_path, monkeypatch, {NAMES[1]: [502]})
    assert done is None
    assert asked == [*NAMES, NAMES[1]]
    assert not (tmp_path / "family/daily-20260203/receipts.jsonl").exists()


def test_a_server_that_is_down_stops_the_day_early(tmp_path, monkeypatch):
    done, _, asked = day_of(tmp_path, monkeypatch, {name: [503] for name in NAMES})
    assert done is None
    assert asked == NAMES[:3]


def test_a_refusal_stops_the_day_at_once(tmp_path, monkeypatch):
    done, _, asked = day_of(tmp_path, monkeypatch, {NAMES[1]: [403]})
    assert done is None
    assert asked == NAMES[:2]


def test_a_filing_the_provider_has_no_file_for_is_counted_and_the_day_goes_on(tmp_path, monkeypatch):
    done, held, _ = day_of(tmp_path, monkeypatch, {NAMES[1]: [None]})
    assert held == [NAMES[0], *NAMES[2:]]
    assert (done["units"], done["files"], done["missing"]) == (8, 7, 1)


def test_an_empty_answer_is_asked_again_and_never_counted_as_a_filing_the_provider_does_not_have(tmp_path, monkeypatch):
    done, held, asked = day_of(tmp_path, monkeypatch, {NAMES[1]: [b"", b"<filing/>"]})
    assert held == NAMES
    assert asked == [*NAMES, NAMES[1]]
    assert done["missing"] == 0


def test_a_filing_still_empty_when_asked_again_leaves_the_day_incomplete(tmp_path, monkeypatch):
    done, _, asked = day_of(tmp_path, monkeypatch, {NAMES[1]: [b""]})
    assert done is None
    assert asked == [*NAMES, NAMES[1]]
