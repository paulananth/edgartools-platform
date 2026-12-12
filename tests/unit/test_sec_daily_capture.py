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
TICKERS = "https://www.sec.gov/files/company_tickers_exchange.json"


def submissions(cik: int) -> str:
    return f"https://data.sec.gov/submissions/CIK{cik:010d}.json"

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
    return Provider({capture.index_url(date(2026, 11, 30)): INDEX.encode(), TICKERS: b'{"data": []}',
                     submissions(15): b'{"cik": "15"}', submissions(2000001): b'{"cik": "2000001"}',
                     submissions(2000002): None, **more})


def test_a_date_is_captured_into_the_folder_the_company_load_reads_with_its_observation_and_revision(tmp_path):
    asked = provider()
    counts = capture.capture(str(tmp_path), [date(2026, 11, 30)], asked, clock=lambda: NOON)
    assert counts == [{"date": "2026-11-30", "index_lines": 4, "selected": 4, "units": 3, "files": 3, "missing": 1, "requests": 5}]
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


def test_named_companies_are_captured_into_a_named_folder_the_company_load_reads(tmp_path):
    """Companies no captured day names (their filings fall outside the days captured) are captured by their CIKs: the
    capture file's documents for each, once, into a folder of its own that is no captured date."""
    asked = provider()
    counts = capture.capture_named(str(tmp_path), [2000001, 15, 2000002, 15], asked, clock=lambda: NOON)
    assert counts == {"folder": "sec.submissions.company/named-20261201", "companies": 3, "files": 3, "missing": 1,
                      "requests": 4}
    folder = tmp_path / "sec.submissions.company/named-20261201"
    _, receipts = raw_capture.receipts(raw_capture.located(folder))
    assert sorted(receipts) == [
        "warehouse/bronze/reference/sec/company_tickers_exchange/2026/12/01/company_tickers_exchange.json",
        "warehouse/bronze/submissions/sec/cik=15/main/2026/12/01/CIK0000000015.json",
        "warehouse/bronze/submissions/sec/cik=2000001/main/2026/12/01/CIK0002000001.json"]
    assert capture.captured(str(tmp_path)) == set()  # the daily capture still asks for every date

    spec = importlib.util.spec_from_file_location("load_jobs_for_named", ROOT / "skills/data-operations/scripts/load_jobs.py")
    jobs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(jobs)
    jobs.CAPTURES = str(tmp_path)
    company = jobs.loads({step["name"]: step for step in jobs.load_jobs()}["company"])
    assert [(one["capture"], one.get("revision")) for one in company][1:] == [
        ("sec.submissions.company/named-20261201", 2026120112000000000)]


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
    output = capsys.readouterr()
    assert json.loads(output.out.splitlines()[-1])["total"]["files"] == 6
    events = [json.loads(line.removeprefix("CAPTURE_EVENT ")) for line in output.err.splitlines()]
    assert (events[0]["source"], events[0]["event"], events[0]["requests"]) == ("sec.ownership", "started", 0)
    assert next(event["requests"] for event in events if event["event"] == "progress") == 1
    assert (events[-1]["event"], events[-1]["requests"], events[-1]["exit_code"]) == ("finished", len(asked.asked), 0)
    assert "invented@example.com" not in output.err

    folder = tmp_path / "sec.ownership/daily-20261130-2"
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
        # `daily-20261130` is left out by name in the source's inputs, so a capture of that date takes the next number.
        assert [one["capture"] for one in jobs.loads(step)] == ["sec.ownership/p07-cohort", "sec.ownership/daily-20261130-2"]
    assert capture.main(["--source", "sec.ownership", "--captures", str(tmp_path), "--plan"]) == 0
    assert json.loads(capsys.readouterr().out) == {"newest": "2026-11-30", "dates": []}


def test_a_filing_the_index_names_under_two_ciks_is_captured_once(tmp_path, monkeypatch):
    """The index lists one filing for its issuer and again for each reporting owner; its file is the same."""
    unrelated = [line for line in INDEX.splitlines(keepends=True) if not line.startswith("4 ")]
    index = "".join(unrelated) + "".join(
        f"4           INVENTED OWNER    {cik}  20261130  edgar/data/{cik}/0000000042-26-000001.txt\n" for cik in (42, 43))
    asked = Provider({capture.index_url(date(2026, 11, 30)): index.encode(),
                      "https://www.sec.gov/Archives/edgar/data/42/0000000042-26-000001.txt": b"invented SGML",
                      "https://www.sec.gov/Archives/edgar/data/43/0000000042-26-000001.txt": b"invented SGML"})
    monkeypatch.setattr(transport.httpx, "Client",
                        partial(httpx.Client, transport=httpx.MockTransport(
                            lambda request: httpx.Response(200, content=asked(str(request.url))))))
    monkeypatch.setattr(transport.time, "sleep", lambda pause: None)
    monkeypatch.setenv("EDGAR_IDENTITY", "Invented Name invented@example.com")
    monkeypatch.setattr(capture, "now", lambda: NOON)
    assert capture.main(["--source", "sec.ownership", "--captures", str(tmp_path), "--since", "2026-11-30"]) == 0
    _, receipts = raw_capture.receipts(raw_capture.located(tmp_path / "sec.ownership/daily-20261130-2"))
    assert [key for key in receipts if key.endswith(".txt")] == [
        "warehouse/bronze/filing_artifact/sec/cik=42/0000000042-26-000001/0000000042-26-000001.txt"]
    assert len([url for url in asked.asked if url.endswith(".txt")]) == 1


def test_a_missing_ownership_filing_leaves_the_date_open(tmp_path):
    day = date(2026, 11, 30)
    asked = Provider({capture.index_url(day): INDEX.encode(),
                      "https://www.sec.gov/Archives/edgar/data/2000001/0002000001-26-000003.txt": b"invented",
                      "https://www.sec.gov/Archives/edgar/data/2000002/0002000002-26-000002.txt": None})
    with pytest.raises(ValueError, match="date remains incomplete"):
        capture.capture(str(tmp_path), [day], asked, lambda: NOON, source="sec.ownership")
    assert capture.captured(str(tmp_path), source="sec.ownership") == set()


def test_a_valid_index_with_no_ownership_filings_completes_without_work_for_any_target(tmp_path):
    day = date(2026, 11, 30)
    index = "".join(line for line in INDEX.splitlines(keepends=True) if not line.startswith("4 "))
    asked = Provider({capture.index_url(day): index.encode()})
    counts = capture.capture(str(tmp_path), [day], asked, lambda: NOON, source="sec.ownership")
    assert counts[0]["files"] == 0 and asked.asked == [capture.index_url(day)]
    assert capture.captured(str(tmp_path), source="sec.ownership") == {day}
    folder = tmp_path / "sec.ownership/daily-20261130-2"
    reading = files.source("sec.ownership")
    for target in ("mastering", "security_symbols", "silver"):
        assert loading.cut_bundles(reading, target, folder) == []


def test_later_dates_take_later_revisions_and_the_ticker_catalog_is_asked_once_a_run(tmp_path):
    asked = provider(**{capture.index_url(date(2026, 12, 1)): INDEX.encode()})
    capture.capture(str(tmp_path), [date(2026, 11, 30), date(2026, 12, 1)], asked, clock=lambda: NOON)
    revisions = [capture_folders.delivery(str(tmp_path), folder)["revision"]
                 for folder in capture_folders.complete(str(tmp_path), "sec.submissions.company/daily-*")]
    assert revisions == sorted(revisions) and len(set(revisions)) == 2 and min(revisions) > 0
    assert asked.asked.count(TICKERS) == 1


def test_a_date_with_no_index_has_no_folder_and_the_dates_after_it_go_on(tmp_path):
    asked = provider(**{capture.index_url(date(2026, 11, 27)): None})
    counts = capture.capture(str(tmp_path), [date(2026, 11, 27), date(2026, 11, 30)], asked, clock=lambda: NOON)
    assert counts[0] == {"date": "2026-11-27", "index": "none", "requests": 1}
    assert capture_folders.complete(str(tmp_path), "sec.submissions.company/daily-*") == ["sec.submissions.company/daily-20261130"]


def test_any_other_failure_stops_the_run_and_leaves_that_date_without_receipts_to_capture_again(tmp_path):
    asked = provider()
    del asked.answers[submissions(2000001)]  # the SEC answers it with an error, not a 404
    with pytest.raises(ValueError, match="did not return"):
        capture.capture(str(tmp_path), [date(2026, 11, 30), date(2026, 12, 1)], asked, clock=lambda: NOON)
    assert capture_folders.complete(str(tmp_path), "sec.submissions.company/daily-*") == []
    assert capture.index_url(date(2026, 12, 1)) not in asked.asked
    assert capture.captured(str(tmp_path)) == set()  # the next run captures the stopped date again


def test_every_url_the_capture_asks_for_is_one_its_authority_approves_and_no_other():
    prefixes = capture.prefixes()
    assert prefixes == [capture.INDEX_PREFIX, TICKERS, "https://data.sec.gov/submissions/CIK"]
    for url in (capture.index_url(date(2026, 11, 30)), TICKERS, submissions(15)):
        assert transport.approved_url(url, prefixes, capture.hosts()) == url
    assert capture.index_url(date(2026, 11, 30)) == "https://www.sec.gov/Archives/edgar/daily-index/2026/QTR4/form.20261130.idx"
    with pytest.raises(ValueError, match="outside"):
        transport.approved_url("https://www.sec.gov/Archives/edgar/data/15/x.txt", prefixes, capture.hosts())


def test_a_plan_names_the_window_and_sends_no_request(tmp_path, monkeypatch, capsys):
    (tmp_path / "sec.submissions.company/daily-20261125").mkdir(parents=True)
    (tmp_path / "sec.submissions.company/daily-20261125/receipts.jsonl").write_text("{}\n")
    checked(monkeypatch, capture, "sec_get",
            lambda identity, rate, *, source=capture.DEFAULT_SOURCE, before_request=None: pytest.fail("a plan sends no request"))
    monkeypatch.setattr(capture, "now", lambda: NOON)
    assert capture.main(["--plan", "--captures", str(tmp_path)]) == 0
    output = capsys.readouterr()
    assert json.loads(output.out) == {"newest": "2026-11-25", "dates": ["2026-11-27", "2026-11-30"]}
    assert not output.err


def test_a_capture_needs_the_edgar_identity_and_never_prints_it(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("EDGAR_IDENTITY", raising=False)
    assert capture.main(["--captures", str(tmp_path), "--since", "2026-11-30"]) == 2
    error = capsys.readouterr().err
    assert "EDGAR_IDENTITY" in error
    last = json.loads(error.splitlines()[-1].removeprefix("CAPTURE_EVENT "))
    assert (last["event"], last["requests"], last["exit_code"]) == ("failed", 0, 2)
    monkeypatch.setenv("EDGAR_IDENTITY", "Invented Name invented@example.com")
    monkeypatch.setattr(capture, "now", lambda: NOON)
    checked(monkeypatch, capture, "sec_get", lambda identity, rate, *, source=capture.DEFAULT_SOURCE, before_request=None: provider())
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
    assert (get(TICKERS), get(submissions(15))) == (b"{}", None)
    assert seen == [(TICKERS, "Invented Name invented@example.com"),
                    (submissions(15), "Invented Name invented@example.com")]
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


THIRTEENF = """Form Type   Company Name                                                  CIK         Date Filed  File Name
---------------------------------------------------------------------------------------------------------------------------------
13F-HR      INVENTED MANAGER ONE                                          7000001     20261130    edgar/data/7000001/0007000001-26-000001.txt
13F-HR/A    INVENTED MANAGER TWO                                          7000002     20261130    edgar/data/7000002/0007000002-26-000002.txt
10-Q        INVENTED ALPHA CORP                                           2000001     20261130    edgar/data/2000001/0002000001-26-000009.txt
"""
LISTING = '{"directory": {"item": [{"name": "primary_doc.xml"}, {"name": "invented_table.xml"}, {"name": "x.html"}]}}'
FILING = "https://www.sec.gov/Archives/edgar/data/{cik}/{nodash}/"


def thirteenf(**more) -> Provider:
    answers = {capture.index_url(date(2026, 11, 30)): THIRTEENF.encode()}
    for cik, nodash in ((7000001, "000700000126000001"), (7000002, "000700000226000002")):
        base = FILING.format(cik=cik, nodash=nodash)
        answers[base + "index.json"] = LISTING.encode()
        answers[base + "invented_table.xml"] = f"<informationTable>{cik}</informationTable>".encode()
    return Provider({**answers, **more})


def test_13f_information_tables_are_captured_from_each_filings_listing_in_the_cohort_layout(tmp_path):
    asked = thirteenf()
    counts = capture.capture(str(tmp_path), [date(2026, 11, 30)], asked, lambda: NOON, source="sec.thirteenf.securities")
    assert counts == [{"date": "2026-11-30", "index_lines": 3, "selected": 2, "units": 2, "files": 2, "missing": 0, "requests": 5}]
    assert [url.rsplit("/", 1)[-1] for url in asked.asked] == [
        "form.20261130.idx", "index.json", "invented_table.xml", "index.json", "invented_table.xml"]  # the cover page is never asked
    folder = tmp_path / "sec.thirteenf.securities/daily-20261130"
    _, receipts = raw_capture.receipts(raw_capture.located(folder))
    assert sorted(receipts) == ["cik=7000001/accession=0007000001-26-000001/information_table.xml",
                                "cik=7000002/accession=0007000002-26-000002/information_table.xml", "index/form.20261130.idx"]
    assert (folder / "cik=7000002/accession=0007000002-26-000002/information_table.xml").read_text() == "<informationTable>7000002</informationTable>"


@pytest.mark.parametrize("listing, why", [
    (None, "date remains incomplete"),
    ('{"directory": {"item": [{"name": "primary_doc.xml"}, {"name": "x.html"}]}}', "date remains incomplete"),
    ('{"directory": {"item": [{"name": "a.xml"}, {"name": "b.xml"}]}}', "written twice")])
def test_a_filing_whose_listing_is_missing_or_names_two_tables_leaves_the_date_open(tmp_path, listing, why):
    base = FILING.format(cik=7000001, nodash="000700000126000001")
    asked = thirteenf(**{base + "index.json": None if listing is None else listing.encode(),
                         base + "a.xml": b"<a/>", base + "b.xml": b"<b/>"})
    with pytest.raises(ValueError, match=why):
        capture.capture(str(tmp_path), [date(2026, 11, 30)], asked, lambda: NOON, source="sec.thirteenf.securities")
    assert capture.captured(str(tmp_path), source="sec.thirteenf.securities") == set()


def test_a_source_with_only_a_capture_file_is_captured_by_the_same_loop_with_no_code(tmp_path, monkeypatch):
    """The loop names no source: an invented source whose file says forms, one document and a folder is captured."""
    checked(monkeypatch, capture, "load_capture", lambda source, root=None: {
        "folder": "invented.source", "forms": ["10-Q"], "index": "receipted", "documents": [{
            "url": "https://www.sec.gov/Archives/edgar/data/{cik}/{accession}.txt", "into": "{cik}/{form}-{accession}.txt",
            "unique_by": ["cik", "accession"]}]})
    asked = Provider({capture.index_url(date(2026, 11, 30)): INDEX.encode(),
                      "https://www.sec.gov/Archives/edgar/data/2000001/0002000001-26-000001.txt": b"invented"})
    counts = capture.capture(str(tmp_path), [date(2026, 11, 30)], asked, lambda: NOON, source="invented.source")
    assert counts[0]["files"] == 1 and counts[0]["selected"] == 1
    _, receipts = raw_capture.receipts(raw_capture.located(tmp_path / "invented.source/daily-20261130"))
    assert sorted(receipts) == ["2000001/10-Q-0002000001-26-000001.txt", "index/form.20261130.idx"]


@pytest.mark.parametrize("body, why", [
    ("provider: x\nfolder: x\ndocuments: []\nunknown: 1\n", "keys are"),
    ("provider: x\ndocuments: []\n", "folder and documents are required"),
    ("folder: x\ndocuments: []\n", "provider, folder and documents are required"),
    ("provider: x\nfolder: x\ndocuments:\n- {url: a}\n", "a document rule holds"),
    ("provider: x\nfolder: x\nindex: elsewhere\ndocuments: []\n", "index is receipted or kept"),
    ("provider: x\nfolder: x\ndocuments:\n- {url: a, into: b, on_missing: ignore}\n", "a document rule holds")])
def test_a_capture_file_with_a_key_this_command_does_not_read_is_refused(tmp_path, body, why):
    (tmp_path / "rules").mkdir()
    (tmp_path / "sources/invented").mkdir(parents=True)
    (tmp_path / "sources/invented/capture.yaml").write_text(body)
    with pytest.raises(ValueError, match=why):
        capture.load_capture("invented", tmp_path / "rules")


def test_a_source_with_no_capture_file_is_refused(tmp_path):
    (tmp_path / "rules").mkdir()
    (tmp_path / "sources").mkdir()
    with pytest.raises(ValueError, match="no capture file"):
        capture.load_capture("invented", tmp_path / "rules")


def test_an_empty_answer_for_a_document_is_as_missing_as_no_answer(tmp_path):
    day = date(2026, 11, 30)
    asked = Provider({capture.index_url(day): INDEX.encode(),
                      "https://www.sec.gov/Archives/edgar/data/2000001/0002000001-26-000003.txt": b"",
                      "https://www.sec.gov/Archives/edgar/data/2000002/0002000002-26-000002.txt": b"invented"})
    with pytest.raises(ValueError, match="date remains incomplete"):
        capture.capture(str(tmp_path), [day], asked, lambda: NOON, source="sec.ownership")
    assert capture.captured(str(tmp_path), source="sec.ownership") == set()


def test_two_filings_of_one_company_are_two_selected_rows_and_one_unit_for_the_company_capture(tmp_path):
    index = INDEX + "10-K        INVENTED ALPHA CORP                                           2000001     20261130    edgar/data/2000001/0002000001-26-000010.txt\n"
    asked = provider(**{capture.index_url(date(2026, 11, 30)): index.encode()})
    (count,) = capture.capture(str(tmp_path), [date(2026, 11, 30)], asked, lambda: NOON)
    assert (count["selected"], count["units"]) == (5, 3)


ADV_LISTING = json.dumps({"advFilingData": {
    "2026": {"files": [{"fileName": "ADV_Filing_Data_20260601_20260630.zip", "year": "2026"},
                       {"fileName": "ADV_Filing_Data_20260701_20260731.zip", "year": "2026"},
                       {"fileName": "ADV_Other_20260701_20260731.zip", "year": "2026"}]},
    "note": "a text value is no mapping",
    "2025": {"files": [{"fileName": "ADV_Filing_Data_20251201_20251231.zip", "year": "2025"}]},
    "empty": {}}}).encode()
LISTED = "https://invented.example/reports/listing.json"


def listing_capture(**more):
    return {"provider": "invented", "folder": "invented.adv", "listing": {
        "url": LISTED, "items": "advFilingData.*.files", "field": "fileName",
        "pick": r"ADV_Filing_Data_(?P<start>[0-9]{8})_(?P<end>[0-9]{8})\.zip", "delivery": "monthly-{end:.6}"},
        "documents": [{"url": "https://invented.example/reports/{year}/{fileName}", "into": "{fileName}"}], **more}


def test_a_listing_names_the_files_its_pick_matches_and_a_folder_for_each():
    found = capture.listed(listing_capture(), ADV_LISTING)
    assert [(one["name"], one["fileName"], one["year"]) for one in found] == [
        ("monthly-202512", "ADV_Filing_Data_20251201_20251231.zip", "2025"),
        ("monthly-202606", "ADV_Filing_Data_20260601_20260630.zip", "2026"),
        ("monthly-202607", "ADV_Filing_Data_20260701_20260731.zip", "2026")]
    with pytest.raises(ValueError, match="0 items match"):
        capture.listed(listing_capture(), b'{"advFilingData": {"2026": {"files": []}}}')
    renamed = ADV_LISTING.replace(b"20260701_20260731.zip", b"20260701_20260731_v2.zip")
    with pytest.raises(ValueError, match="1 unexpected publication"):
        capture.listed(listing_capture(), renamed)


@pytest.mark.parametrize("held, since, until, most, names", [
    ([], date(2026, 6, 1), None, None, ["monthly-202606", "monthly-202607"]),
    ([], date(2026, 6, 1), date(2026, 6, 30), None, ["monthly-202606"]),
    ([], date(2025, 1, 1), None, 2, ["monthly-202512", "monthly-202606"]),
    (["monthly-202606"], None, None, None, ["monthly-202607"]),  # after the first held
    (["monthly-202512", "monthly-202607"], None, None, None, ["monthly-202606"]),  # a gap between held ones is filled
    (["monthly-202607"], None, None, None, []),  # an earlier month than the first held is not captured without --since
    (["monthly-202606"], date(2025, 1, 1), None, None, ["monthly-202512", "monthly-202607"])])  # never a held one again
def test_the_deliveries_to_capture_are_the_listed_ones_with_no_folder_after_the_newest_held_or_since(held, since, until, most, names):
    found = capture.listed(listing_capture(), ADV_LISTING)
    assert [one["name"] for one in capture.pending(held, found, since, until, most)] == names


def test_a_first_listing_capture_names_its_start():
    with pytest.raises(ValueError, match="--since"):
        capture.pending([], capture.listed(listing_capture(), ADV_LISTING), None, None, None)


def test_each_listed_file_is_captured_into_its_own_folder_with_its_observation_and_revision(tmp_path, monkeypatch):
    checked(monkeypatch, capture, "load_capture", lambda source, root=None: listing_capture())
    asked = Provider({"https://invented.example/reports/2026/ADV_Filing_Data_20260701_20260731.zip": b"invented zip",
                      "https://invented.example/reports/2025/ADV_Filing_Data_20251201_20251231.zip": b"older invented zip"})
    chosen = [one for one in capture.listed(listing_capture(), ADV_LISTING) if one["name"] in ("monthly-202512", "monthly-202607")]
    counts = capture.capture_listing(str(tmp_path), chosen, asked, lambda: NOON, source="invented.adv")
    assert counts == [{"delivery": "monthly-202512", "files": 1, "requests": 1}, {"delivery": "monthly-202607", "files": 1, "requests": 1}]
    assert capture.held_deliveries(str(tmp_path), listing_capture()) == ["monthly-202512", "monthly-202607"]
    folder = tmp_path / "invented.adv/monthly-202607"
    assert (folder / "ADV_Filing_Data_20260701_20260731.zip").read_bytes() == b"invented zip"
    revisions = [capture_folders.delivery(str(tmp_path), f"invented.adv/{name}")["revision"] for name in ("monthly-202512", "monthly-202607")]
    assert revisions == sorted(revisions) and len(set(revisions)) == 2


def test_a_listed_file_the_provider_no_longer_serves_leaves_its_delivery_open(tmp_path, monkeypatch):
    checked(monkeypatch, capture, "load_capture", lambda source, root=None: listing_capture())
    asked = Provider({"https://invented.example/reports/2026/ADV_Filing_Data_20260701_20260731.zip": None})
    chosen = [one for one in capture.listed(listing_capture(), ADV_LISTING) if one["name"] == "monthly-202607"]
    with pytest.raises(ValueError, match="delivery remains incomplete"):
        capture.capture_listing(str(tmp_path), chosen, asked, lambda: NOON, source="invented.adv")
    assert capture.held_deliveries(str(tmp_path), listing_capture()) == []


def test_a_listing_capture_has_no_forms_and_exactly_the_listing_keys(tmp_path):
    (tmp_path / "rules").mkdir()
    (tmp_path / "sources/invented").mkdir(parents=True)
    for body, why in ((listing_capture(forms=["10-Q"]), "no forms or index"),
                      ({**listing_capture(), "listing": {"url": LISTED}}, "exactly"),
                      ({**listing_capture(), "listing": {**listing_capture()["listing"], "delivery": "{end}"}}, "hyphen")):
        (tmp_path / "sources/invented/capture.yaml").write_text(json.dumps(body))
        with pytest.raises(ValueError, match=why):
            capture.load_capture("invented", tmp_path / "rules")


def test_the_adv_capture_file_approves_only_the_provider_listing_and_the_directory_of_its_files():
    spec = capture.load_capture("iapd.adv")
    assert capture.prefixes("iapd.adv") == ["https://reports.adviserinfo.sec.gov/reports/foia/reports_metadata.json",
                                            "https://reports.adviserinfo.sec.gov/reports/foia/advFilingData/"]
    assert capture.delivery_prefix(spec) == "monthly-"


QUARTER_LISTING = b'''<html><body>
<a href="/datasets/2026q3_report.zip">Third quarter</a>
<a href="/datasets/2025q4_report.zip">Fourth quarter</a>
<a href="/datasets/2026q2_report.zip">Second quarter</a>
<a href="/readme.pdf">Definitions</a>
</body></html>'''


def quarterly_capture():
    spec = listing_capture()
    spec["listing"] = {"url": "https://invented.example/reports", "format": "html", "items": "//a[contains(@href, '/datasets/')]", "field": "href",
                       "pick": r"/datasets/(?P<year>[0-9]{4})q(?P<quarter>[1-4])_report\.zip", "delivery": "quarterly-{year}q{quarter}"}
    spec["documents"] = [{"url": "https://invented.example{href}", "into": "{year}q{quarter}_report.zip", "on_missing": "stop"}]
    return spec


def test_html_publications_supply_calendar_quarters_for_window_selection():
    found = capture.listed(quarterly_capture(), QUARTER_LISTING)
    assert [(one["name"], one["end"]) for one in found] == [
        ("quarterly-2025q4", "20251231"), ("quarterly-2026q2", "20260630"), ("quarterly-2026q3", "20260930")]
    assert [one["name"] for one in capture.pending([], found, date(2026, 4, 1), date(2026, 6, 30), None)] == ["quarterly-2026q2"]


@pytest.mark.parametrize("changed, reason", [
    (b"<html><a href='/readme'>Definitions</a></html>", "0 items match"),
    (QUARTER_LISTING.replace(b"2026q3_report.zip", b"2026q3_report_v2.zip"), "unexpected publication"),
    (QUARTER_LISTING.replace(b'"/datasets/2026q3', b'"https://invented.example/datasets/2026q3'), "unexpected publication"),
    (QUARTER_LISTING.replace(b"</body>", b'<a href="/datasets/2026q2_report.zip" title="other">Other</a></body>'), "conflicting")])
def test_an_html_listing_cannot_silently_hide_changed_publications(changed, reason):
    with pytest.raises(ValueError, match=reason):
        capture.listed(quarterly_capture(), changed)


def test_a_quarter_capture_retains_bytes_and_replay_requests_only_the_listing(tmp_path, monkeypatch, capsys):
    spec = quarterly_capture()
    checked(monkeypatch, capture, "load_capture", lambda source, root=None: spec)
    url = "https://invented.example/datasets/2026q2_report.zip"
    asked = Provider({spec["listing"]["url"]: QUARTER_LISTING, url: b"invented archive bytes"})
    checked(monkeypatch, capture, "sec_get", lambda identity, rate, *, source=capture.DEFAULT_SOURCE, before_request=None: asked)
    monkeypatch.setenv("EDGAR_IDENTITY", "invented contact")
    args = ["--source", "invented", "--captures", str(tmp_path), "--since", "2026-04-01", "--until", "2026-06-30"]
    assert capture.main(args) == 0
    folder = tmp_path / spec["folder"] / "quarterly-2026q2"
    assert (folder / "2026q2_report.zip").read_bytes() == b"invented archive bytes"
    receipts = (folder / "receipts.jsonl").read_bytes()
    assert asked.asked == [spec["listing"]["url"], url]
    asked.asked.clear()
    assert capture.main(args) == 0
    assert asked.asked == [spec["listing"]["url"]]
    assert (folder / "receipts.jsonl").read_bytes() == receipts
    assert json.loads(capsys.readouterr().out.splitlines()[-1])["total"]["deliveries"] == 0


def test_a_missing_quarter_archive_leaves_no_completed_delivery(tmp_path, monkeypatch):
    spec = quarterly_capture()
    checked(monkeypatch, capture, "load_capture", lambda source, root=None: spec)
    found = capture.listed(spec, QUARTER_LISTING)
    chosen = capture.pending([], found, date(2026, 4, 1), date(2026, 6, 30), None)
    asked = Provider({"https://invented.example/datasets/2026q2_report.zip": None})
    with pytest.raises(ValueError, match="delivery remains incomplete"):
        capture.capture_listing(str(tmp_path), chosen, asked, lambda: NOON, source="invented")
    assert capture.held_deliveries(str(tmp_path), spec) == []


def test_an_html_listing_configuration_is_loaded_without_a_source_specific_branch(tmp_path):
    (tmp_path / "rules").mkdir()
    path = tmp_path / "sources/invented/capture.yaml"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(quarterly_capture()))
    assert capture.load_capture("invented", tmp_path / "rules")["listing"]["format"] == "html"


def filing_list(tmp_path, *rows, cik="0000000042"):
    """A company's filing list as the SEC publishes it: parallel columns, newest first."""
    columns = {name: [row[n] for row in rows] for n, name in enumerate(("accessionNumber", "form", "filingDate"))}
    path = tmp_path / "list.json"
    path.write_text(json.dumps({"cik": cik, "filings": {"recent": columns, "files": []}}))
    return path


LISTED = (("0000000077-26-000003", "4", "2026-11-20"), ("0000000042-26-000002", "10-K", "2026-02-01"),
          ("0000000042-25-000001", "3/A", "2025-03-04"), ("0000000042-19-000001", "4", "2019-05-06"))


def test_a_company_s_listed_filings_are_captured_into_one_folder_that_every_target_loads(tmp_path, monkeypatch, capsys):
    urls = [f"https://www.sec.gov/Archives/edgar/data/42/{accession}.txt"
            for accession in ("0000000042-25-000001", "0000000077-26-000003")]
    asked = Provider({url: f"invented SGML {url[-10:]}".encode() for url in urls})
    checked(monkeypatch, capture, "sec_get", lambda *args, **kwargs: asked)
    monkeypatch.setattr(capture, "now", lambda: datetime(2026, 12, 8, 12, tzinfo=timezone.utc))
    monkeypatch.setenv("EDGAR_IDENTITY", "Invented Name invented@example.com")
    captures, listed_in = tmp_path / "captures", filing_list(tmp_path, *LISTED)
    command = ["--source", "sec.ownership", "--captures", str(captures), "--filing-list", str(listed_in), "--since", "2020-01-01"]

    assert capture.main(command) == 0
    assert asked.asked == urls  # the forms the capture file names, filed since the date; not the 10-K, not 2019
    total = json.loads(capsys.readouterr().out.splitlines()[-1])["total"]
    assert (total["selected"], total["files"], total["requests"]) == (2, 2, 2)
    folder = captures / "sec.ownership/company-0000000042-20261208"
    _, receipts = raw_capture.receipts(raw_capture.located(folder))
    assert sorted(receipts) == [f"warehouse/bronze/filing_artifact/sec/cik=42/{Path(url).stem}/{Path(url).name}" for url in urls]
    assert (folder / "index/list.json").read_bytes() == listed_in.read_bytes()

    spec = importlib.util.spec_from_file_location("load_jobs_for_company", ROOT / "skills/data-operations/scripts/load_jobs.py")
    jobs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(jobs)
    jobs.CAPTURES = str(captures)
    steps = [step for step in jobs.load_jobs() if step["source"] == "sec.ownership"]
    assert {step["target"] for step in steps} == {"mastering", "security_symbols", "silver"}
    for step in steps:
        assert jobs.loads(step)[-1]["capture"] == "sec.ownership/company-0000000042-20261208"
        assert jobs.loads(step)[-1]["revision"] == 2026120812000000000


def test_a_plan_of_a_filing_list_counts_its_filings_and_sends_no_request(tmp_path, monkeypatch, capsys):
    checked(monkeypatch, capture, "sec_get", lambda *args, **kwargs: pytest.fail("a plan asked the provider"))
    assert capture.main(["--source", "sec.ownership", "--captures", str(tmp_path / "captures"), "--plan",
                         "--filing-list", str(filing_list(tmp_path, *LISTED)), "--until", "2025-12-31"]) == 0
    assert json.loads(capsys.readouterr().out) == {"selected": 2, "from": "2019-05-06", "to": "2025-03-04"}
    assert not (tmp_path / "captures").exists()


@pytest.mark.parametrize("source, body, why", [
    ("sec.ownership", '{"data": []}', "Not a filing list"),
    ("sec.ownership", '{"cik": "42", "filings": {"recent": {"accessionNumber": [], "form": [], "filingDate": []}}}',
     "names no filing"),
    ("iapd.adv", None, "a capture file with forms")])
def test_a_filing_list_that_cannot_be_captured_is_refused_before_any_request(tmp_path, monkeypatch, capsys, source, body, why):
    checked(monkeypatch, capture, "sec_get", lambda *args, **kwargs: pytest.fail("a refused list asked the provider"))
    path = filing_list(tmp_path, *LISTED)
    if body:
        path.write_text(body)
    assert capture.main(["--source", source, "--captures", str(tmp_path / "captures"), "--plan",
                         "--filing-list", str(path)]) == 2
    assert why in capsys.readouterr().err


def test_a_second_capture_of_a_company_on_one_day_is_refused_without_a_request(tmp_path, monkeypatch, capsys):
    asked = Provider({"https://www.sec.gov/Archives/edgar/data/42/0000000077-26-000003.txt": b"invented SGML"})
    checked(monkeypatch, capture, "sec_get", lambda *args, **kwargs: asked)
    monkeypatch.setattr(capture, "now", lambda: NOON)
    monkeypatch.setenv("EDGAR_IDENTITY", "Invented Name invented@example.com")
    command = ["--source", "sec.ownership", "--captures", str(tmp_path / "captures"), "--since", "2026-11-01",
               "--filing-list", str(filing_list(tmp_path, *LISTED))]
    assert capture.main(command) == 0
    assert capture.main(command) == 2
    assert "is complete" in capsys.readouterr().err
    assert len(asked.asked) == 1


def test_a_day_the_load_leaves_out_is_captured_again_into_a_folder_the_load_reads(tmp_path, monkeypatch, capsys):
    """`daily-20261130` is left out in the ownership inputs, so that day's filings are not held: it is the first captured
    day too, and the window still starts there."""
    day, captures = date(2026, 11, 30), str(tmp_path)
    capture_folders.write(captures, "sec.ownership/daily-20261130", [("index/form.20261130.idx", b"invented")],
                          capture.stamped(NOON, 0))
    monkeypatch.setattr(capture, "now", lambda: NOON)
    assert capture.main(["--source", "sec.ownership", "--captures", captures, "--plan"]) == 0
    assert json.loads(capsys.readouterr().out) == {"newest": None, "dates": ["2026-11-30"]}

    url = "https://www.sec.gov/Archives/edgar/data/2000001/0002000001-26-000003.txt"
    other = "https://www.sec.gov/Archives/edgar/data/2000002/0002000002-26-000002.txt"
    asked = Provider({capture.index_url(day): INDEX.encode(), url: b"invented", other: b"invented too"})
    capture.capture(captures, [day], asked, lambda: NOON, source="sec.ownership")
    capsys.readouterr()

    spec = importlib.util.spec_from_file_location("load_jobs_for_left_out", ROOT / "skills/data-operations/scripts/load_jobs.py")
    jobs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(jobs)
    jobs.CAPTURES = captures
    silver = next(step for step in jobs.load_jobs() if step["name"] == "ownership-silver")
    assert [one["capture"] for one in jobs.loads(silver)][1:] == ["sec.ownership/daily-20261130-2"]
    assert capture.main(["--source", "sec.ownership", "--captures", captures, "--plan"]) == 0
    assert json.loads(capsys.readouterr().out) == {"newest": "2026-11-30", "dates": []}
