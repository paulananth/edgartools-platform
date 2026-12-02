"""The SEC daily capture: the business dates due, the companies each day's form index names, and one folder a date in the
layout the company load reads. Every request goes to a fake; every value is invented."""
from __future__ import annotations

import importlib.util
import json
import re
from datetime import date, datetime, timezone
from functools import partial
from pathlib import Path

import httpx
import pytest

import capture_folders
from edgar_warehouse.mdm import raw_capture
from edgar_warehouse.rules import files, loading
from edgar_warehouse.workers import provider_transport as transport
from tests.support.patching import checked

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("sec_daily_capture", ROOT / "scripts/ops/sec_daily_capture.py")
capture = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(capture)
NOON = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)  # 07:00 in New York
INDEX = """Description:           Daily Index of EDGAR Dissemination Feed by Form Type
Last Data Received:    November 30, 2026
Comments:              webmaster@sec.gov
Anonymous FTP:         ftp://ftp.sec.gov/edgar/

Form Type   Company Name                                                  CIK         Date Filed  File Name
---------------------------------------------------------------------------------------------------------------------------------
10-Q        INVENTED ALPHA CORP                                           2000001     20261130    edgar/data/2000001/0002000001-26-000001.txt
4           INVENTED BETA HOLDINGS INC                                    2000002     20261130    edgar/data/2000002/0002000002-26-000002.txt
4           INVENTED ALPHA CORP                                           2000001     20261130    edgar/data/2000001/0002000001-26-000003.txt
SC 13G/A    INVENTED GAMMA  TRUST                                         15          20261130    edgar/data/15/0000000015-26-000004.txt
"""


def test_federal_holidays_are_observed_on_the_nearest_weekday_and_juneteenth_counts_from_2021():
    assert sorted(capture.federal_holidays(2027)) == [
        date(2027, 1, 1), date(2027, 1, 18), date(2027, 2, 15), date(2027, 5, 31), date(2027, 6, 18), date(2027, 7, 5),
        date(2027, 9, 6), date(2027, 10, 11), date(2027, 11, 11), date(2027, 11, 25), date(2027, 12, 24), date(2027, 12, 31)]
    assert capture.business_day(date(2020, 6, 19)) and not capture.business_day(date(2021, 6, 18))


@pytest.mark.parametrize("now, since, until, most, dates", [
    (NOON, None, None, None, [date(2026, 11, 27), date(2026, 11, 30)]),  # Thanksgiving and the weekend have no index
    (datetime(2026, 12, 1, 10, 59, tzinfo=timezone.utc), None, None, None, [date(2026, 11, 27)]),  # 05:59: Monday not due
    (NOON, None, date(2026, 11, 27), None, [date(2026, 11, 27)]),
    (NOON, None, None, 1, [date(2026, 11, 27)])])
def test_the_window_runs_from_the_first_captured_date_to_the_latest_date_due(now, since, until, most, dates):
    assert capture.window({date(2026, 11, 25)}, since, until, most, now) == dates


def test_a_date_between_captured_ones_that_has_no_folder_is_asked_again():
    held = {date(2026, 11, 24), date(2026, 11, 30)}
    assert capture.window(held, None, None, None, NOON) == [date(2026, 11, 25), date(2026, 11, 27)]


def test_the_first_capture_names_its_start_and_a_later_start_may_reach_back_past_the_captured_dates():
    assert capture.window(set(), date(2026, 11, 30), None, None, NOON) == [date(2026, 11, 30)]
    with pytest.raises(ValueError, match="--since"):
        capture.window(set(), None, None, None, NOON)
    assert capture.window({date(2026, 11, 30)}, date(2026, 11, 27), None, None, NOON) == [date(2026, 11, 27)]


@pytest.mark.parametrize("most", ["0", "-1"])
def test_a_run_captures_at_least_one_date_when_it_is_bounded(tmp_path, most):
    with pytest.raises(SystemExit):
        capture.main(["--plan", "--captures", str(tmp_path), "--since", "2026-11-30", "--max-dates", most])


@pytest.mark.parametrize("answer", [
    b"<html><body>Request rate exceeded</body></html>",
    b"",
    INDEX.replace("20261130    edgar", "2026-11-30    edgar").encode(),
    re.sub(r"TRUST +15", "TRUST 15", INDEX).encode()])  # one filing line of four unread
def test_an_answer_that_is_not_wholly_an_index_leaves_the_date_to_capture_again(tmp_path, answer):
    asked = provider(**{capture.index_url(date(2026, 11, 30)): answer})
    with pytest.raises(ValueError, match="form index"):
        capture.capture(str(tmp_path), [date(2026, 11, 30)], asked, clock=lambda: NOON)
    assert capture_folders.complete(str(tmp_path), "sec.submissions.company/daily-*") == []
    assert asked.asked == [capture.index_url(date(2026, 11, 30))]


def test_an_index_names_its_filings_and_each_company_once():
    filings = capture.filings(INDEX.encode())
    assert filings[-1] == ("SC 13G/A", 15, "edgar/data/15/0000000015-26-000004.txt")
    assert sorted({filing.cik for filing in filings}) == [15, 2000001, 2000002]


class Provider:
    """The SEC as the capture asks it: an answer a URL, None for a 404, an error for a URL it was not given."""

    def __init__(self, answers: dict[str, bytes | None]):
        self.answers, self.asked = answers, []

    def __call__(self, url: str) -> bytes | None:
        self.asked.append(url)
        if url not in self.answers:
            raise ValueError("Provider did not return 200 or conditional 304")
        return self.answers[url]


def provider(**more) -> Provider:
    return Provider({capture.index_url(date(2026, 11, 30)): INDEX.encode(), capture.TICKERS: b'{"data": []}',
                     capture.submissions_url(15): b'{"cik": "15"}', capture.submissions_url(2000001): b'{"cik": "2000001"}',
                     capture.submissions_url(2000002): None, **more})


def test_a_date_is_captured_into_the_folder_the_company_load_reads_with_its_observation_and_revision(tmp_path):
    asked = provider()
    counts = capture.capture(str(tmp_path), [date(2026, 11, 30)], asked, clock=lambda: NOON)
    assert counts == [{"date": "2026-11-30", "index_lines": 4, "companies": 3, "files": 3, "missing": 1, "requests": 5}]
    folder = tmp_path / "sec.submissions.company/daily-20261130"
    _, receipts = raw_capture.receipts(raw_capture.located(folder))
    assert sorted(receipts) == [
        "warehouse/bronze/reference/sec/company_tickers_exchange/2026/12/01/company_tickers_exchange.json",
        "warehouse/bronze/submissions/sec/cik=15/main/2026/12/01/CIK0000000015.json",
        "warehouse/bronze/submissions/sec/cik=2000001/main/2026/12/01/CIK0002000001.json"]
    assert (folder / "index/form.20261130.idx").read_text() == INDEX
    assert capture_folders.delivery(str(tmp_path), "sec.submissions.company/daily-20261130") == {
        "facts": {"observed_at": "2026-12-01T12:00:00+00:00"}, "revision": 2026120112000000000}

    spec = importlib.util.spec_from_file_location("load_jobs_for_capture", ROOT / "skills/data-operations/scripts/load_jobs.py")
    jobs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(jobs)
    jobs.CAPTURES = str(tmp_path)
    company = jobs.loads({step["name"]: step for step in jobs.load_jobs()}["company"])
    assert [(one["capture"], one["facts"]["observed_at"], one.get("revision")) for one in company][1:] == [
        ("sec.submissions.company/daily-20261130", "2026-12-01T12:00:00+00:00", 2026120112000000000)]


def test_ownership_captures_every_named_form_and_amendment_for_all_three_targets(tmp_path, monkeypatch, capsys):
    forms = ("3", "3/A", "4", "4/A", "5", "5/A")
    paths = [f"edgar/data/42/0000000042-26-{n:06d}.txt" for n in range(1, 7)]
    unrelated = [line for line in INDEX.splitlines(keepends=True) if not line.startswith("4 ")]
    index = "".join(unrelated) + "".join(
        f"{form:12}INVENTED OWNER    42  20261130  {path}\n" for form, path in zip(forms, paths, strict=True))
    urls = [f"https://www.sec.gov/Archives/{path}" for path in paths]
    asked = Provider({capture.index_url(date(2026, 11, 30)): index.encode(),
                      **{url: f"invented SGML {n}".encode() for n, url in enumerate(urls)}})
    monkeypatch.setattr(transport.httpx, "Client",
                        partial(httpx.Client, transport=httpx.MockTransport(
                            lambda request: httpx.Response(200, content=asked(str(request.url))))))
    monkeypatch.setattr(transport.time, "sleep", lambda pause: None)
    monkeypatch.setenv("EDGAR_IDENTITY", "Invented Name invented@example.com")
    monkeypatch.setattr(capture, "now", lambda: NOON)
    assert capture.main(["--source", "sec.ownership", "--captures", str(tmp_path), "--since", "2026-11-30"]) == 0
    assert asked.asked == [capture.index_url(date(2026, 11, 30)), *urls]
    assert json.loads(capsys.readouterr().out.splitlines()[-1])["total"]["files"] == 6

    folder = tmp_path / "sec.ownership/daily-20261130"
    _, receipts = raw_capture.receipts(raw_capture.located(folder))
    assert sorted(receipts) == ["index/form.20261130.idx", *[
        f"warehouse/bronze/filing_artifact/sec/cik=42/{Path(path).stem}/{Path(path).name}" for path in paths]]
    for n, key in enumerate(sorted(receipts)[1:]):
        assert (folder / capture_folders.inside(key)).read_bytes() == f"invented SGML {n}".encode()
    assert (folder / "index/form.20261130.idx").read_bytes() == index.encode()

    spec = importlib.util.spec_from_file_location("load_jobs_for_ownership", ROOT / "skills/data-operations/scripts/load_jobs.py")
    jobs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(jobs)
    jobs.CAPTURES = str(tmp_path)
    steps = {step["target"]: step for step in jobs.load_jobs() if step["source"] == "sec.ownership"}
    assert steps.keys() == {"mastering", "security_symbols", "silver"}
    for step in steps.values():
        assert [(one["capture"], one.get("revision")) for one in jobs.loads(step)] == [
            ("sec.ownership/p07-cohort", None), ("sec.ownership/daily-20261130", 2026120112000000000)]
    assert capture.main(["--source", "sec.ownership", "--captures", str(tmp_path), "--plan"]) == 0
    assert json.loads(capsys.readouterr().out) == {"newest": "2026-11-30", "dates": []}


def test_a_missing_ownership_filing_leaves_the_date_open(tmp_path):
    day = date(2026, 11, 30)
    asked = Provider({capture.index_url(day): INDEX.encode(),
                      "https://www.sec.gov/Archives/edgar/data/2000002/0002000002-26-000002.txt": None})
    with pytest.raises(ValueError, match="date remains incomplete"):
        capture.capture(str(tmp_path), [day], asked, lambda: NOON, source=capture.OWNERSHIP)
    assert capture.captured(str(tmp_path), source=capture.OWNERSHIP) == set()


def test_a_valid_index_with_no_ownership_filings_completes_without_work_for_any_target(tmp_path):
    day = date(2026, 11, 30)
    index = "".join(line for line in INDEX.splitlines(keepends=True) if not line.startswith("4 "))
    asked = Provider({capture.index_url(day): index.encode()})
    counts = capture.capture(str(tmp_path), [day], asked, lambda: NOON, source=capture.OWNERSHIP)
    assert counts[0]["files"] == 0 and asked.asked == [capture.index_url(day)]
    assert capture.captured(str(tmp_path), source=capture.OWNERSHIP) == {day}
    folder = tmp_path / "sec.ownership/daily-20261130"
    reading = files.source("sec.ownership")
    for target in ("mastering", "security_symbols", "silver"):
        assert loading.cut_bundles(reading, target, folder) == []


def test_later_dates_take_later_revisions_and_the_ticker_catalog_is_asked_once_a_run(tmp_path):
    asked = provider(**{capture.index_url(date(2026, 12, 1)): INDEX.encode()})
    capture.capture(str(tmp_path), [date(2026, 11, 30), date(2026, 12, 1)], asked, clock=lambda: NOON)
    revisions = [capture_folders.delivery(str(tmp_path), folder)["revision"]
                 for folder in capture_folders.complete(str(tmp_path), "sec.submissions.company/daily-*")]
    assert revisions == sorted(revisions) and len(set(revisions)) == 2 and min(revisions) > 0
    assert asked.asked.count(capture.TICKERS) == 1


def test_a_date_with_no_index_has_no_folder_and_the_dates_after_it_go_on(tmp_path):
    asked = provider(**{capture.index_url(date(2026, 11, 27)): None})
    counts = capture.capture(str(tmp_path), [date(2026, 11, 27), date(2026, 11, 30)], asked, clock=lambda: NOON)
    assert counts[0] == {"date": "2026-11-27", "index": "none", "requests": 1}
    assert capture_folders.complete(str(tmp_path), "sec.submissions.company/daily-*") == ["sec.submissions.company/daily-20261130"]


def test_any_other_failure_stops_the_run_and_leaves_that_date_without_receipts_to_capture_again(tmp_path):
    asked = provider()
    del asked.answers[capture.submissions_url(2000001)]  # the SEC answers it with an error, not a 404
    with pytest.raises(ValueError, match="did not return"):
        capture.capture(str(tmp_path), [date(2026, 11, 30), date(2026, 12, 1)], asked, clock=lambda: NOON)
    assert capture_folders.complete(str(tmp_path), "sec.submissions.company/daily-*") == []
    assert capture.index_url(date(2026, 12, 1)) not in asked.asked
    assert capture.captured(str(tmp_path)) == set()  # the next run captures the stopped date again


def test_every_url_the_capture_asks_for_is_one_its_authority_approves_and_no_other():
    prefixes = capture.prefixes()
    for url in (capture.index_url(date(2026, 11, 30)), capture.TICKERS, capture.submissions_url(15)):
        assert transport.approved_url(url, prefixes, "sec.conditional") == url
    assert capture.index_url(date(2026, 11, 30)) == "https://www.sec.gov/Archives/edgar/daily-index/2026/QTR4/form.20261130.idx"
    with pytest.raises(ValueError, match="outside"):
        transport.approved_url("https://www.sec.gov/Archives/edgar/data/15/x.txt", prefixes, "sec.conditional")


def test_a_plan_names_the_window_and_sends_no_request(tmp_path, monkeypatch, capsys):
    (tmp_path / "sec.submissions.company/daily-20261125").mkdir(parents=True)
    (tmp_path / "sec.submissions.company/daily-20261125/receipts.jsonl").write_text("{}\n")
    checked(monkeypatch, capture, "sec_get",
            lambda identity, rate, *, source=capture.COMPANY: pytest.fail("a plan sends no request"))
    monkeypatch.setattr(capture, "now", lambda: NOON)
    assert capture.main(["--plan", "--captures", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out) == {"newest": "2026-11-25", "dates": ["2026-11-27", "2026-11-30"]}


def test_a_capture_needs_the_edgar_identity_and_never_prints_it(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("EDGAR_IDENTITY", raising=False)
    assert capture.main(["--captures", str(tmp_path), "--since", "2026-11-30"]) == 2
    assert "EDGAR_IDENTITY" in capsys.readouterr().err
    monkeypatch.setenv("EDGAR_IDENTITY", "Invented Name invented@example.com")
    monkeypatch.setattr(capture, "now", lambda: NOON)
    checked(monkeypatch, capture, "sec_get", lambda identity, rate, *, source=capture.COMPANY: provider())
    assert capture.main(["--captures", str(tmp_path), "--since", "2026-11-30"]) == 0
    out = capsys.readouterr().out
    assert "invented@example.com" not in out and json.loads(out.splitlines()[-1])["total"]["files"] == 3


def test_a_request_carries_the_identity_takes_404_as_absent_and_never_leaves_its_approved_urls(monkeypatch):
    seen = []

    def sec(request):
        seen.append((str(request.url), request.headers["User-Agent"]))
        return httpx.Response(404) if request.url.path.endswith("CIK0000000015.json") else httpx.Response(200, content=b"{}")
    monkeypatch.setattr(transport.httpx, "Client", partial(httpx.Client, transport=httpx.MockTransport(sec)))
    monkeypatch.setattr(transport.time, "sleep", lambda pause: None)
    get = capture.sec_get("Invented Name invented@example.com", 9)
    assert (get(capture.TICKERS), get(capture.submissions_url(15))) == (b"{}", None)
    assert seen == [(capture.TICKERS, "Invented Name invented@example.com"),
                    (capture.submissions_url(15), "Invented Name invented@example.com")]
    with pytest.raises(ValueError, match="outside"):
        get("https://www.sec.gov/cgi-bin/browse-edgar")
    assert len(seen) == 2


def test_a_daily_folder_ranks_in_the_merge_above_a_forced_load_before_it_and_below_one_after_it(tmp_path, monkeypatch):
    """A forced load publishes every delivery at its own time's revision; a daily folder captured after it must still
    supersede it, or every later day's records lose to it."""
    from edgar_warehouse.mdm.evidence import assertion
    from edgar_warehouse.mdm.survivorship import current_claims

    spec = importlib.util.spec_from_file_location("load_jobs_for_ranks", ROOT / "skills/data-operations/scripts/load_jobs.py")
    jobs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(jobs)

    def forced(at: str) -> int:
        monkeypatch.setenv(jobs.FORCE, at)
        given = jobs.arguments({"name": "company", "source": "s", "target": "t", "capture": "a/b", "workers": 1, "bundles": 1,
                                "minutes": 5, "capture_run": "l-company", "position": 7})
        return int(given[given.index("--revision") + 1])

    capture.capture(str(tmp_path), [date(2026, 11, 30)], provider(), clock=lambda: NOON)
    daily = capture_folders.delivery(str(tmp_path), "sec.submissions.company/daily-20261130")["revision"]

    def chosen(*published: tuple[int, str]) -> str:
        readings = [assertion(source_code="sec.company", record_key="2000001", publication_key=f"p{revision}", revision=revision,
                              effective_at="2026-09-01T00:00:00+00:00", kind="company", fields={"legal_name": name})
                    for revision, name in published]
        (claim,) = current_claims(readings, "2026-12-31T00:00:00+00:00", set()).values()
        return claim["fields"]["legal_name"]["value"]
    assert chosen((0, "INVENTED ALPHA OLD"), (daily, "INVENTED ALPHA NEW")) == "INVENTED ALPHA NEW"
    assert chosen((forced("2026-12-01T11:00:00Z"), "INVENTED ALPHA FORCED"), (daily, "INVENTED ALPHA NEW")) == "INVENTED ALPHA NEW"
    assert chosen((forced("2026-12-01T13:00:00Z"), "INVENTED ALPHA FORCED"), (daily, "INVENTED ALPHA NEW")) == "INVENTED ALPHA FORCED"
