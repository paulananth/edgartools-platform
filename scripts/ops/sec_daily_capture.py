#!/usr/bin/env python3
"""Capture the companies each business day's SEC form index names, one folder a date, in the layout the company load reads.

    sec_daily_capture.py --plan                       the dates it would capture; sends no request
    sec_daily_capture.py [--until D] [--max-dates N]  capture them, oldest first
    sec_daily_capture.py --since D ...                the first capture, when no daily folder exists yet

The dates are every business date with no complete `sec.submissions.company/daily-<yyyymmdd>` folder under the captures
folder (`CAPTURES` or `--captures`: a folder, or s3://bucket/prefix), from the first captured date (or `--since`) to the
latest date whose index is due: 06:00 New York time the next day. Saturdays, Sundays and US federal holidays have none.

For each date: the form index (a 404 means the SEC published none: no folder, the run goes on, and the next run asks
again; an answer that names no filing, or holds a filing line that cannot be read, stops the run), the exchange
ticker catalog (once a run), and the submissions file of each company the index names (a 404 skips that company and is
counted). Any other failure stops the run. The folder holds them as `all-76230` does, keyed by the date they were fetched,
with the index beside them (`index/`) and `delivery.json`: the fetch's start as `observed_at`, and a revision of that time
and the date's place in the run, so a later date's records rank above an earlier one's, and above a forced load's before it. Its receipts are written last: a date the run did not finish has
none, and the next run captures it again.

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
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/data-operations/scripts"))  # capture_folders
import capture_folders  # noqa: E402

FOLDERS = "sec.submissions.company/daily-*"
DATED = re.compile(r"daily-(\d{8})")
INDEX = "https://www.sec.gov/Archives/edgar/daily-index/{day:%Y}/QTR{quarter}/form.{day:%Y%m%d}.idx"
TICKERS = "https://www.sec.gov/files/company_tickers_exchange.json"
SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
# The index and the ticker catalog are this command's own requests. They are approved here, not in the source's rules:
# sources/sec.company/source.yaml is part of the source's processing identity, so a prefix added there would make the
# next load process every captured company file again.
OWN_PREFIXES = ("https://www.sec.gov/Archives/edgar/daily-index/", TICKERS)
LINE = re.compile(r"^(?P<form>\S[\S ]*?)\s{2,}(?P<company>.+?)\s{2,}(?P<cik>\d{1,10})\s+(?P<date>\d{8})\s+(?P<file>edgar/data/\S+)")
NEW_YORK = ZoneInfo("America/New_York")
DUE_HOUR = 6
MONDAY, THURSDAY = 0, 3

Get = Callable[[str], "bytes | None"]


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


def captured(captures: str) -> set[date]:
    """The dates that have a complete daily folder."""
    found = capture_folders.complete(captures, FOLDERS)
    for folder in found:
        if not DATED.fullmatch(Path(folder).name):
            raise ValueError(f"{folder} is not a daily folder (daily-<yyyymmdd>): every folder the pattern names is loaded")
    return {datetime.strptime(Path(folder).name[len("daily-"):], "%Y%m%d").date() for folder in found}


def index_url(day: date) -> str:
    return INDEX.format(day=day, quarter=(day.month - 1) // 3 + 1)


def submissions_url(cik: int) -> str:
    return SUBMISSIONS.format(cik=cik)


def filings(index: bytes) -> list[tuple[str, int]]:
    """Each filing line of a form index as (form, CIK); its header and rule lines name no filing. Refused unless it names a
    filing and every line that names a filed document is read: a company of an unread line would never be captured."""
    lines = index.decode("latin-1").splitlines()
    found = [(line, LINE.match(line)) for line in lines]
    unread = sum(1 for line, match in found if not match and "edgar/data/" in line)
    named = [(match["form"], int(match["cik"])) for _, match in found if match]
    if unread or not named:
        raise ValueError(f"Not a form index this capture reads: {len(named)} filing lines read, {unread} unread")
    return named


def fetched_on(at: datetime) -> str:
    return f"{at.astimezone(timezone.utc):%Y/%m/%d}"


def capture(captures: str, dates: list[date], get: Get, clock: Callable[[], datetime]) -> list[dict]:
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
        companies = sorted({cik for _, cik in named})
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
        rows = capture_folders.write(captures, f"sec.submissions.company/daily-{day:%Y%m%d}", files(), stated,
                                     kept=[(f"index/form.{day:%Y%m%d}.idx", index)])
        done.append({"date": day.isoformat(), "index_lines": len(named), "companies": len(companies), "files": len(rows),
                     "missing": missing, "requests": asked})
        print(json.dumps(done[-1]), flush=True)
    return done


def prefixes() -> list[str]:
    """The URL prefixes this capture may ask for: the company source's submissions feed, and its own two."""
    from edgar_warehouse.rules import files

    return [*files.source("sec.company")["acquisition"]["feeds"]["submissions"]["url_prefixes"], *OWN_PREFIXES]


def sec_get(identity: str, rate: int) -> Get:
    """A GET to the SEC through the platform's request code: an approved URL, the identity, at most `rate` a second; None
    for a 404."""
    from edgar_warehouse.workers import provider_transport as transport

    approved = prefixes()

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
    parser.add_argument("--plan", action="store_true", help="print the dates it would capture and send no request")
    parser.add_argument("--captures", default=capture_folders.CAPTURES, help="the captures folder (default: CAPTURES)")
    parser.add_argument("--since", type=date.fromisoformat,
                        help="the first date (default: the first captured; required when no daily folder exists)")
    parser.add_argument("--until", type=date.fromisoformat, help="the last date (default: the latest due)")
    parser.add_argument("--max-dates", type=at_least_one, help="capture at most this many dates")
    parser.add_argument("--rate", type=int, default=9, choices=range(1, 10), metavar="1-9", help="requests a second (default 9)")
    args = parser.parse_args(argv)
    try:
        held = captured(args.captures)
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
    done = capture(args.captures, dates, sec_get(identity, args.rate), now)
    total = {name: sum(one.get(name, 0) for one in done) for name in ("index_lines", "companies", "files", "missing", "requests")}
    print(json.dumps({"total": {"dates": len(done), "without_index": sum("index" in one for one in done), **total}}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
