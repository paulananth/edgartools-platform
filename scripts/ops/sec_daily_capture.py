#!/usr/bin/env python3
"""Capture SEC company submissions or ownership filings named by each business day's form index.

    sec_daily_capture.py --plan                       the dates it would capture; sends no request
    sec_daily_capture.py [--until D] [--max-dates N]  capture them, oldest first
    sec_daily_capture.py --since D ...                the first capture, when no daily folder exists yet

`--source sec.ownership` captures Forms 3, 4 and 5 and their amendments as complete SGML submissions.
The default, `--source sec.company`, captures submissions JSON and the exchange ticker catalog.
Each uses its own daily-<yyyymmdd> folders under `CAPTURES` or `--captures` (local or S3).
The window runs from the first captured date (or `--since`) to the latest date whose index is due:
06:00 New York time the next day. Saturdays, Sundays and US federal holidays are excluded.

An index 404 leaves the date open. An unreadable index or missing ownership filing stops the capture
without completing the date. A missing company submissions file is counted and skipped.
Each completed folder keeps its index and `delivery.json` (observation time and revision).
Receipts are written last; a valid index with no ownership filings is an index-only delivery.

Every request carries the EDGAR identity (`EDGAR_IDENTITY`, from ~/.config/edgartools/edgar.env; never printed), at most
9 a second. stdout holds counts only: one JSON line a date, then the run's total.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from itertools import chain
from pathlib import Path
from typing import Callable, Iterator, NamedTuple
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/data-operations/scripts"))  # capture_folders
import capture_folders  # noqa: E402

COMPANY = "sec.company"
OWNERSHIP = "sec.ownership"
CAPTURE_PARENTS = {COMPANY: "sec.submissions.company", OWNERSHIP: OWNERSHIP}
DATED = re.compile(r"daily-(\d{8})")
ARCHIVES = "https://www.sec.gov/Archives/"
INDEX_PREFIX = f"{ARCHIVES}edgar/daily-index/"
INDEX = INDEX_PREFIX + "{day:%Y}/QTR{quarter}/form.{day:%Y%m%d}.idx"
TICKERS = "https://www.sec.gov/files/company_tickers_exchange.json"
SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
OWNERSHIP_FORMS = frozenset({"3", "4", "5", "3/A", "4/A", "5/A"})
SUBMISSION_PATH = re.compile(r"edgar/data/(?P<cik>[0-9]{1,10})/(?P<accession>[0-9]{10}-[0-9]{2}-[0-9]{6})\.txt")
# The index and the ticker catalog are this command's own requests. They are approved here, not in the source's rules:
# sources/sec.company/source.yaml is part of the source's processing identity, so a prefix added there would make the
# next load process every captured company file again.
LINE = re.compile(r"^(?P<form>\S[\S ]*?)\s{2,}(?P<company>.+?)\s{2,}(?P<cik>\d{1,10})\s+(?P<date>\d{8})\s+(?P<file>edgar/data/\S+)")
NEW_YORK = ZoneInfo("America/New_York")
DUE_HOUR = 6
MONDAY, THURSDAY = 0, 3

Get = Callable[[str], "bytes | None"]


class Filing(NamedTuple):
    form: str
    cik: int
    path: str


def federal_holidays(year: int) -> set[date]:
    """The days of a year on which a US federal holiday is observed: a fixed date on the Friday before a Saturday or the
    Monday after a Sunday, so the next year's New Year's Day on a Saturday is observed on this year's December 31."""
    def nth(month: int, weekday: int, n: int) -> date:
        first = date(year, month, 1)
        return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))

    def last(month: int, weekday: int) -> date:
        end = date(year, month + 1, 1) - timedelta(days=1)
        return end - timedelta(days=(end.weekday() - weekday) % 7)

    def observed(day: date) -> date:
        return day + timedelta(days={5: -1, 6: 1}.get(day.weekday(), 0))

    fixed = [(1, 1), (7, 4), (11, 11), (12, 25), *([(6, 19)] if year >= 2021 else [])]
    days = ({observed(date(year, month, day)) for month, day in fixed} | {observed(date(year + 1, 1, 1))}
            | {nth(1, MONDAY, 3), nth(2, MONDAY, 3), last(5, MONDAY), nth(9, MONDAY, 1), nth(10, MONDAY, 2), nth(11, THURSDAY, 4)})
    return {day for day in days if day.year == year}


def business_day(day: date) -> bool:
    return day.weekday() < 5 and day not in federal_holidays(day.year)


def latest_due(now: datetime) -> date:
    """The latest date whose index is due: a date's index is due at 06:00 New York time the next day."""
    return (now.astimezone(NEW_YORK) - timedelta(hours=DUE_HOUR)).date() - timedelta(days=1)


def window(held: set[date], since: date | None, until: date | None, most: int | None, now: datetime) -> list[date]:
    """The business dates to capture, oldest first: those with no folder from `since` (else the first captured date) to the
    latest date due, or `until`, at most `most` of them."""
    if not held and since is None:
        raise ValueError("No daily folder exists yet: name the first date with --since")
    start = since or min(held)
    end = min(until, latest_due(now)) if until else latest_due(now)
    dates = [start + timedelta(days=n) for n in range((end - start).days + 1)]
    return [day for day in dates if business_day(day) and day not in held][:most]


def captured(captures: str, *, source: str = COMPANY) -> set[date]:
    """The dates that have a complete daily folder."""
    found = capture_folders.complete(captures, f"{CAPTURE_PARENTS[source]}/daily-*")
    for folder in found:
        if not DATED.fullmatch(Path(folder).name):
            raise ValueError(f"{folder} is not a daily folder (daily-<yyyymmdd>): every folder the pattern names is loaded")
    return {datetime.strptime(Path(folder).name[len("daily-"):], "%Y%m%d").date() for folder in found}


def index_url(day: date) -> str:
    return INDEX.format(day=day, quarter=(day.month - 1) // 3 + 1)


def submissions_url(cik: int) -> str:
    return SUBMISSIONS.format(cik=cik)


def filings(index: bytes) -> list[Filing]:
    """Read every filing line of a form index; never silently drop an unread filing."""
    lines = index.decode("latin-1").splitlines()
    found = [(line, LINE.match(line)) for line in lines]
    unread = sum(1 for line, match in found if not match and "edgar/data/" in line)
    named = [Filing(match["form"], int(match["cik"]), match["file"]) for _, match in found if match]
    if unread or not named:
        raise ValueError(f"Not a form index this capture reads: {len(named)} filing lines read, {unread} unread")
    return named


def fetched_on(at: datetime) -> str:
    return f"{at.astimezone(timezone.utc):%Y/%m/%d}"


def ownership_files(paths: list[str], get: Get) -> Iterator[tuple[str, bytes]]:
    """Keep complete submissions under the SEC archive CIK and accession."""
    for path in paths:
        match = SUBMISSION_PATH.fullmatch(path)
        if match is None:
            raise ValueError("An ownership index row does not name a complete SEC submission")
        body = get(f"{ARCHIVES}{path}")
        if not body:
            raise ValueError("An indexed ownership filing has no response body; the date remains incomplete")
        cik, accession = match["cik"], match["accession"]
        yield f"warehouse/bronze/filing_artifact/sec/cik={cik}/{accession}/{accession}.txt", body


def capture(
    captures: str, dates: list[date], get: Get, clock: Callable[[], datetime], *, source: str = COMPANY
) -> list[dict]:
    """Capture each date into its folder, oldest first, and print its counts; the counts of every date."""
    catalog: list[tuple[str, bytes]] = []
    asked = 0

    def counted(url: str) -> bytes | None:
        nonlocal asked
        asked += 1
        return get(url)

    def tickers() -> tuple[str, bytes]:
        if not catalog:
            body = counted(TICKERS)
            if body is None:
                raise ValueError("The SEC answered 404 for its exchange ticker catalog")
            catalog.append((f"warehouse/bronze/reference/sec/company_tickers_exchange/{fetched_on(clock())}/"
                            "company_tickers_exchange.json", body))
        return catalog[0]

    done = []
    for place, day in enumerate(dates):
        asked, started = 0, clock()
        index = counted(index_url(day))
        if index is None:
            done.append({"date": day.isoformat(), "index": "none", "requests": asked})
            print(json.dumps(done[-1]), flush=True)
            continue
        named = filings(index)
        companies = sorted({row.cik for row in named}) if source == COMPANY else []
        missing = 0

        def files():
            nonlocal missing
            yield tickers()
            for cik in companies:
                body = counted(submissions_url(cik))
                if body is None:
                    missing += 1
                    continue
                yield f"warehouse/bronze/submissions/sec/cik={cik}/main/{fetched_on(clock())}/CIK{cik:010d}.json", body

        stated = {"facts": {"observed_at": started.astimezone(timezone.utc).replace(microsecond=0).isoformat()},
                  "revision": capture_folders.revision(started, place)}
        index_file = (f"index/form.{day:%Y%m%d}.idx", index)
        folder = f"{CAPTURE_PARENTS[source]}/daily-{day:%Y%m%d}"
        if source == OWNERSHIP:
            paths = list(dict.fromkeys(row.path for row in named if row.form in OWNERSHIP_FORMS))
            # Receipt the index even on a day with no filings. All ownership targets read only *.txt.
            rows = capture_folders.write(captures, folder, chain((index_file,), ownership_files(paths, counted)), stated)
            counts = {"files": len(rows) - 1}
        else:
            rows = capture_folders.write(captures, folder, files(), stated, kept=[index_file])
            counts = {"companies": len(companies), "files": len(rows), "missing": missing}
        done.append({"date": day.isoformat(), "index_lines": len(named), **counts, "requests": asked})
        print(json.dumps(done[-1]), flush=True)
    return done


def prefixes(source: str = COMPANY) -> list[str]:
    """Use only the provider paths needed by the selected capture."""
    if source == OWNERSHIP:
        return [INDEX_PREFIX, f"{ARCHIVES}edgar/data/"]
    from edgar_warehouse.rules import files

    return [INDEX_PREFIX, TICKERS, *files.source(COMPANY)["acquisition"]["feeds"]["submissions"]["url_prefixes"]]


def sec_get(identity: str, rate: int, *, source: str = COMPANY) -> Get:
    """A GET to the SEC through the platform's request code: an approved URL, the identity, at most `rate` a second; None
    for a 404."""
    from edgar_warehouse.workers import provider_transport as transport

    approved = prefixes(source)

    def get(url: str) -> bytes | None:
        body = io.BytesIO()
        answer = transport.fetch(transport.approved_url(url, approved, "sec.conditional"), identity, max_bytes=None,
                                 requests_per_second=rate, before_request=lambda: None, absent_ok=True, sink=body)
        return None if answer.status == 404 else body.getvalue()
    return get


def now() -> datetime:
    return datetime.now(timezone.utc)


def at_least_one(text: str) -> int:
    count = int(text)
    if count < 1:
        raise argparse.ArgumentTypeError(f"a whole number of one or more, not {count}")
    return count


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", choices=CAPTURE_PARENTS, default=COMPANY,
                        help="the SEC source to capture (default: sec.company)")
    parser.add_argument("--plan", action="store_true", help="print the dates it would capture and send no request")
    parser.add_argument("--captures", default=capture_folders.CAPTURES, help="the captures folder (default: CAPTURES)")
    parser.add_argument("--since", type=date.fromisoformat,
                        help="the first date (default: the first captured; required when no daily folder exists)")
    parser.add_argument("--until", type=date.fromisoformat, help="the last date (default: the latest due)")
    parser.add_argument("--max-dates", type=at_least_one, help="capture at most this many dates")
    parser.add_argument("--rate", type=int, default=9, choices=range(1, 10), metavar="1-9", help="requests a second (default 9)")
    args = parser.parse_args(argv)
    try:
        held = captured(args.captures, source=args.source)
        dates = window(held, args.since, args.until, args.max_dates, now())
    except ValueError as refused:
        print(refused, file=sys.stderr)
        return 2
    if args.plan:
        print(json.dumps({"newest": max(held).isoformat() if held else None, "dates": [day.isoformat() for day in dates]}))
        return 0
    identity = os.environ.get("EDGAR_IDENTITY")
    if not identity:
        print("EDGAR_IDENTITY is not set: source ~/.config/edgartools/edgar.env in your own terminal", file=sys.stderr)
        return 2
    done = capture(args.captures, dates, sec_get(identity, args.rate, source=args.source), now, source=args.source)
    fields = ("files",) if args.source == OWNERSHIP else ("companies", "files", "missing")
    total = {name: sum(one.get(name, 0) for one in done) for name in ("index_lines", *fields, "requests")}
    print(json.dumps({"total": {"dates": len(done), "without_index": sum("index" in one for one in done), **total}}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
