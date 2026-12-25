#!/usr/bin/env python3
"""Capture the documents each business day's SEC form index names, as each source's `capture.yaml` says.

    sec_daily_capture.py --source S --checklist                  the dates it would capture; sends no request
    sec_daily_capture.py --source S [--until D] [--max-dates N]  capture them, oldest first
    sec_daily_capture.py --source S --since D ...                the first capture, when no daily folder exists yet
    sec_daily_capture.py --source S --ciks F --zip Z             those companies from a downloaded bulk file; no request
    sec_daily_capture.py --source S --filing-list F [--since D] [--until D] [--checklist]
                                                                 one company's filings, as its captured list names them

A source adds a capture with a file, `sources/<source>/capture.yaml`, and no code (the file's keys are listed in
`CAPTURE_KEYS` below). The index rows it selects (by form) become units; each document rule turns a unit into one URL
(or, with `expand`, one URL per file a listing names) and a file name inside the folder. `sec.company`, `sec.ownership`
and `sec.thirteenf.securities` are three such files.
A source whose files a provider lists in a JSON file, not in a daily index (a monthly bulk file), says `listing` instead of
`forms`: the listing's URL, the path to its items (`*` takes every value of a mapping), the item field and regular
expression that pick a file, and a folder name for each (`monthly-{end:.6}`). Each picked file not yet in a complete folder is
one delivery; `--checklist` for such a source sends one request, the listing, and names the deliveries it would capture.
An HTML listing sets `format: html`: `items` is an XPath selecting publication elements and `field` is their attribute
(such as `href`). Select publication candidates broadly enough that a changed filename is refused, not hidden.
Named `year` and `quarter` pattern groups supply the calendar quarter's end date when there is no `end` group.
Each source uses its own daily-<yyyymmdd> folders under `CAPTURES` or `--captures` (local or S3).
A filing list is a company's submissions file already captured (`CIK##########.json`). `--filing-list` takes the filings
it lists of the capture file's forms, filed between `--since` and `--until`, into one folder `company-<cik>-<yyyymmdd>`
that keeps the list; it asks for the filings alone. The list's older pages are not read.

A date whose only folders the source's inputs leave out (`except`) is due again, into daily-<yyyymmdd>-2.
The window runs from the first captured date (or `--since`) to the latest date whose index is due:
06:00 New York time the next day. Saturdays, Sundays and US federal holidays are excluded.

An index 404 leaves the date open. An unreadable index, or a document the rule says must exist (`on_missing: stop`),
stops the capture without completing the date; a document marked `on_missing: skip` is counted and skipped.
An empty answer is a failure of the server, never a missing document: it is asked again, and still empty it leaves the date open.
Each completed folder keeps its index and `delivery.json` (observation time and revision). Receipts are written last.
A completed local folder is then read as its load will read it: the line counts the documents `refused`, and stderr names each.

Every request carries the EDGAR identity (`EDGAR_IDENTITY`, from edgar.env in the configuration folder, `bezalel.config_home`; never printed), at most
9 a second. stdout holds counts only: one JSON line a date, then the run's total.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
import time
import zipfile
from calendar import monthrange
from datetime import date, datetime, timedelta, timezone
from itertools import chain
from pathlib import Path
from typing import Callable, NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/data-operations/scripts"))  # capture_folders
import capture_folders  # noqa: E402
import capture_reads  # noqa: E402
from capture_coverage import NEW_YORK, business_day, latest_due  # noqa: E402
from capture_progress import CaptureProgress  # noqa: E402
from bezalel.config_home import config_home  # noqa: E402
from bezalel.workers import provider_transport as transport  # noqa: E402

DEFAULT_SOURCE = "sec.company"
DATED = re.compile(r"daily-(\d{8})(?:-\d+)?")  # a day captured again takes the next number
ARCHIVES = "https://www.sec.gov/Archives/"
INDEX_PREFIX = f"{ARCHIVES}edgar/daily-index/"
INDEX = INDEX_PREFIX + "{day:%Y}/QTR{quarter}/form.{day:%Y%m%d}.idx"
ACCESSION = re.compile(r"(?P<accession>[0-9]{10}-[0-9]{2}-[0-9]{6})")
# A capture file's keys. Every document URL is approved by the capture file itself (the fixed text of each URL up to its
# first `{`), not by the source's rules: a prefix added to a source's rules would make the next load process every
# captured file again.
CAPTURE_KEYS = {"provider", "folder", "forms", "index", "documents", "listing", "coverage"}  # coverage: capture_coverage.py reads it
LISTING_KEYS = {"url", "items", "field", "pick", "delivery"}
DOCUMENT_KEYS = {"url", "into", "once", "unique_by", "path_pattern", "on_missing", "expand"}
EXPAND_KEYS = {"url", "items", "field", "pick"}
UNIT_FIELDS = ("form", "cik", "path", "accession", "accession_nodash")
LINE = re.compile(r"^(?P<form>\S[\S ]*?)\s{2,}(?P<company>.+?)\s{2,}(?P<cik>\d{1,10})\s+(?P<date>\d{8})\s+(?P<file>edgar/data/\S+)")

Get = Callable[[str], "bytes | None"]


class Filing(NamedTuple):
    form: str
    cik: int
    path: str


class Asking:
    """A GET that counts the requests it sends."""

    def __init__(self, get: "Get"):
        self.get, self.asked = get, 0

    def __call__(self, url: str) -> "bytes | None":
        self.asked += 1
        return self.get(url)


def stamped(started: datetime, place: int) -> dict:
    """What a delivery folder states: its observation time and a revision that ranks it after the folders before it."""
    return {"facts": {"observed_at": started.astimezone(timezone.utc).replace(microsecond=0).isoformat()},
            "revision": capture_folders.revision(started, place)}


def picked(body: bytes, items: str, field: str, pattern: str, *, format: str = "json") -> list[tuple[dict, "re.Match"]]:
    """JSON items at a dotted path (`*` takes mapping values), or HTML element attributes at an XPath; each with its
    field's pattern match. An absent path gives no items."""
    if format == "html":
        from lxml import html

        found = [dict(node.attrib) for node in html.fromstring(body).xpath(items)]
    elif format == "json":
        nodes = [json.loads(body)]
        for step in items.split("."):
            nodes = [value for node in nodes if isinstance(node, dict)
                     for value in (node.values() if step == "*" else [node[step]] if step in node else [])]
        found = [item for node in nodes for item in (node if isinstance(node, list) else [node]) if isinstance(item, dict)]
    else:
        raise ValueError("A listing format is json or html")
    return [(item, match) for item in found if (match := re.fullmatch(pattern, str(item.get(field, ""))))]


def window(held: set[date], since: date | None, until: date | None, most: int | None, now: datetime,
           left_out: set[date] = frozenset()) -> list[date]:
    """The business dates to capture, oldest first: those not held from `since` (else the first captured date, a date only
    `left_out` of the load included) to the latest date due, or `until`, at most `most` of them."""
    if not held | left_out and since is None:
        raise ValueError("No daily folder exists yet: name the first date with --since")
    start = since or min(held | left_out)
    end = min(until, latest_due(now)) if until else latest_due(now)
    dates = [start + timedelta(days=n) for n in range((end - start).days + 1)]
    return [day for day in dates if business_day(day) and day not in held][:most]


def load_capture(source: str, root: Path | None = None) -> dict:
    """The capture file of a source, refused unless it holds only the keys this command reads."""
    from bezalel.rules import files

    path = files.sources_root(root) / source / "capture.yaml"
    if not path.is_file():
        raise ValueError(f"{source} has no capture file: sources/{source}/capture.yaml")
    body = files.load(path)
    extra = set(body) - CAPTURE_KEYS
    if extra or not {"provider", "folder", "documents"} <= set(body) or body.get("index", "receipted") not in ("receipted", "kept"):
        raise ValueError(f"{path}: keys are {sorted(CAPTURE_KEYS)}; provider, folder and documents are required; "
                         "index is receipted or kept")
    if "listing" in body:
        listing = body["listing"]
        if ({"forms", "index"} & set(body) or not LISTING_KEYS <= set(listing) or set(listing) - (LISTING_KEYS | {"format"})
                or listing.get("format", "json") not in ("json", "html") or not listing["delivery"].split("{")[0].endswith("-")):
            raise ValueError(f"{path}: a listing capture has no forms or index, and its listing holds exactly {sorted(LISTING_KEYS)}; "
                             "plus optional format (json or html); the delivery name starts with a fixed word and a hyphen (monthly-...)")
    for rule in body["documents"]:
        wrong = (set(rule) - DOCUMENT_KEYS) | (set(rule.get("expand", {})) - EXPAND_KEYS)
        if wrong or "url" not in rule or "into" not in rule or rule.get("on_missing", "stop") not in ("stop", "skip"):
            raise ValueError(f"{path}: a document rule holds {sorted(DOCUMENT_KEYS)}; url and into are required")
    return body


def dated_folders(captures: str, source: str) -> dict[str, date]:
    """The complete daily folders of a source, by name, with their date."""
    found = {}
    for folder in capture_folders.complete(captures, f"{load_capture(source)['folder']}/daily-*"):
        named = DATED.fullmatch(Path(folder).name)
        if not named:
            raise ValueError(f"{folder} is not a daily folder (daily-<yyyymmdd>): every folder the pattern names is loaded")
        found[Path(folder).name] = datetime.strptime(named[1], "%Y%m%d").date()
    return found


def excepted(source: str) -> set[str]:
    """The folder names the source's inputs leave out of its load (`except`): what they hold is not loaded."""
    from bezalel.rules import files

    path = files.sources_root() / source / "inputs.yaml"
    inputs = (files.load(path).get("inputs") or {}) if path.is_file() else {}
    return {name for entry in inputs.values() for name in entry.get("except", ())}


def captured(captures: str, *, source: str = DEFAULT_SOURCE) -> set[date]:
    """The dates that have a complete daily folder the load reads."""
    left = excepted(source)
    return {day for name, day in dated_folders(captures, source).items() if name not in left}


def next_folder(captures: str, source: str, day: date) -> str:
    """The folder a date is captured into: daily-<yyyymmdd>, or the next number whose folder is neither complete nor left
    out of the load."""
    taken = set(dated_folders(captures, source)) | excepted(source)
    name, number = f"daily-{day:%Y%m%d}", 1
    while name in taken:
        number += 1
        name = f"daily-{day:%Y%m%d}-{number}"
    return f"{load_capture(source)['folder']}/{name}"


def delivery_prefix(spec: dict) -> str:
    return spec["listing"]["delivery"].split("{")[0]


def held_deliveries(captures: str, spec: dict) -> list[str]:
    """The names of the complete delivery folders of a listing capture, in name order."""
    prefix = delivery_prefix(spec)
    return sorted(Path(folder).name for folder in capture_folders.complete(captures, f"{spec['folder']}/{prefix}*"))


def listed(spec: dict, body: bytes) -> list[dict]:
    """Each file a listing names that its pick matches: the item's fields and the pick's named groups, with the delivery
    folder's name, in name order. A listing with no match, or an item that starts like a pick and does not match it, is refused, so a changed listing never reads as no news."""
    listing = spec["listing"]
    found = {}
    for item, match in picked(body, listing["items"], listing["field"], listing["pick"], format=listing.get("format", "json")):
        fields = {**item, **match.groupdict()}
        if "end" not in fields and {"year", "quarter"} <= fields.keys():
            year, quarter = int(fields["year"]), int(fields["quarter"])
            if not 1 <= quarter <= 4:
                raise ValueError("A publication quarter is 1 through 4")
            month = quarter * 3
            fields["end"] = date(year, month, monthrange(year, month)[1]).strftime("%Y%m%d")
        name = listing["delivery"].format(**fields)
        if name in found and found[name] != {**fields, "name": name}:
            raise ValueError("A delivery names conflicting publication files")
        found[name] = {**fields, "name": name}
    stem = re.match(r"[A-Za-z0-9_./:-]*", listing["pick"])[0]
    stray = [item for item, _ in picked(body, listing["items"], listing["field"], ".*", format=listing.get("format", "json"))
             if (listing.get("format", "json") == "html" or stem and str(item[listing["field"]]).startswith(stem))
             and not re.fullmatch(listing["pick"], str(item[listing["field"]]))]
    if not found or stray:
        raise ValueError(f"Not a listing this capture reads: {len(found)} items match the pick, {len(stray)} unexpected publication candidates")
    return [found[name] for name in sorted(found)]


def pending(held: list[str], found: list[dict], since: date | None, until: date | None, most: int | None) -> list[dict]:
    """The listed deliveries to capture, oldest first: not held, after the first held one (else from `since`), so a gap or a
    file listed late is captured; at most `most`."""
    if not held and since is None:
        raise ValueError("No delivery folder exists yet: name the first date with --since")
    due = [one for one in found if one["name"] not in held]
    if since is not None:
        due = [one for one in due if one["end"] >= f"{since:%Y%m%d}"]
    elif held:
        due = [one for one in due if one["name"] > min(held)]
    if until is not None:
        due = [one for one in due if one["end"] <= f"{until:%Y%m%d}"]
    return due[:most]


def index_url(day: date) -> str:
    return INDEX.format(day=day, quarter=(day.month - 1) // 3 + 1)


def filings(index: bytes) -> list[Filing]:
    """Read every filing line of a form index; never silently drop an unread filing."""
    lines = index.decode("latin-1").splitlines()
    found = [(line, LINE.match(line)) for line in lines]
    unread = sum(1 for line, match in found if not match and "edgar/data/" in line)
    named = [Filing(match["form"], int(match["cik"]), match["file"]) for _, match in found if match]
    if unread or not named:
        raise ValueError(f"Not a form index this capture reads: {len(named)} filing lines read, {unread} unread")
    return named


def unit_fields(row: Filing) -> dict:
    """What a document rule can name from an index row: form, cik, path, and the accession number the path holds."""
    found = ACCESSION.search(row.path)
    accession = found["accession"] if found else None
    return {"form": row.form, "cik": row.cik, "path": row.path, "accession": accession,
            "accession_nodash": accession.replace("-", "") if accession else None}


def units(rule: dict, rows: list[Filing]) -> list[dict]:
    """The distinct units of a rule, sorted by the fields it names: one document (or listing) each."""
    pattern, by = rule.get("path_pattern"), rule.get("unique_by", ["cik"])
    found = {}
    for row in rows:
        if pattern and not re.fullmatch(pattern, row.path):
            raise ValueError(f"An index row does not match the capture file's path_pattern {pattern}")
        fields = unit_fields(row)
        if any(fields[name] is None for name in by):
            raise ValueError(f"An index row holds no {by} the capture file names")
        found.setdefault(tuple(fields[name] for name in by), fields)
    return [found[key] for key in sorted(found)]


def documents(rule: dict, fields: dict, get: Callable[[str], "bytes | None"], fetched: datetime):
    """The (key, bytes) of each document one unit gives, or None for a document the SEC answered 404 for."""
    fetched = fetched.astimezone(timezone.utc)
    names = [{}]
    if "expand" in rule:
        expand = rule["expand"]
        listing = get(expand["url"].format(**fields, fetched=fetched))
        if listing is None:
            yield None
            return
        names = [{"name": item[expand["field"]]} for item, _ in picked(listing, expand["items"], expand["field"], expand["pick"])]
        if not names:
            yield None  # a listing with no file to pick is a missing document
            return
        if len({rule["into"].format(**fields, **extra, fetched=fetched) for extra in names}) < len(names):
            # Which one is the document is unknown, whichever of them the SEC gives.
            raise ValueError("A listing names several files for one document; the date remains incomplete")
    for extra in names:
        values = {**fields, **extra, "fetched": fetched}
        body = get(rule["url"].format(**values))
        yield None if body is None else (rule["into"].format(**values), body)


DOWN = 3  # a server that fails on this many documents in a row is down, not stuck on one


def fetched(spec: dict, rows: list[Filing], counted: Get, clock: Callable[[], datetime], once: dict, counts: dict, left: str):
    """The (key, bytes) of every document the capture file's rules give for the selected rows; counts units and missing.
    `left` names what stays incomplete when a document that must exist is missing."""
    for number, rule in enumerate(spec["documents"]):
        if rule.get("once"):
            if number not in once:
                once[number] = []
                for found in documents(rule, {}, counted, clock()):
                    if found is None:
                        raise ValueError(f"The SEC answered 404 for {rule['url']}")
                    once[number].append(found)
            yield from once[number]
            continue
        found_units = units(rule, rows)
        counts["units"] += len(found_units)
        failed: list[dict] = []  # the units the server failed on: asked again once, after the others
        in_a_row = 0
        for place, fields in enumerate(chain(found_units, failed)):
            try:
                given = list(documents(rule, fields, counted, clock()))
            except transport.Unanswered as error:
                in_a_row += 1
                if not passing(error.status) or place >= len(found_units) or in_a_row == DOWN:
                    raise
                failed.append(fields)
                continue
            in_a_row = 0
            for found in given:
                if found is not None:
                    yield found
                elif rule.get("on_missing", "stop") == "stop":
                    raise ValueError(f"A named document has no response body; the {left} remains incomplete")
                else:
                    counts["missing"] += 1


def listed_filings(path: Path, spec: dict, since: date | None, until: date | None) -> tuple[int, list[tuple[str, Filing]]]:
    """The company of a captured filing list, and the filings it names of the capture's forms, filed in the window, each
    with its filing date, oldest first."""
    if "forms" not in spec:
        raise ValueError("A filing list is read with a capture file with forms")
    try:
        body = json.loads(path.read_bytes())
        cik, recent = int(body["cik"]), body["filings"]["recent"]
        rows = list(zip(recent["accessionNumber"], recent["form"], recent["filingDate"], strict=True))
    except (KeyError, TypeError, ValueError):
        raise ValueError("Not a filing list: a company's submissions file holds cik and filings.recent") from None
    chosen = sorted((filed, Filing(form, cik, f"edgar/data/{cik}/{accession}.txt")) for accession, form, filed in rows
                    if form in spec["forms"] and (since is None or filed >= since.isoformat())
                    and (until is None or filed <= until.isoformat()))
    if not chosen:
        raise ValueError("The list names no filing of this capture's forms in the window")
    return cik, chosen


def capture_filing_list(captures: str, path: Path, cik: int, rows: list[Filing], get: Get, clock: Callable[[], datetime], *,
                        source: str) -> dict:
    """Capture the listed filings into the company's folder of today, keeping the list; its counts."""
    spec, counted, started = load_capture(source), Asking(get), clock()
    counts = {"units": 0, "missing": 0}
    folder = f"{spec['folder']}/company-{cik:010d}-{started.astimezone(NEW_YORK):%Y%m%d}"
    written = capture_folders.write(captures, folder, fetched(spec, rows, counted, clock, {}, counts, "company folder"), stamped(started, 0),
                                    kept=[(f"index/{path.name}", path.read_bytes())])
    done = {"selected": len(rows), **counts, "files": len(written), "requests": counted.asked}
    print(json.dumps({"total": done}), flush=True)
    return done


def capture(captures: str, dates: list[date], get: Get, clock: Callable[[], datetime], *, source: str = DEFAULT_SOURCE) -> list[dict]:
    """Capture each date into its folder, oldest first, and print its counts; the counts of every date."""
    spec = load_capture(source)
    once: dict[int, list[tuple[str, bytes]]] = {}
    done = []
    for place, day in enumerate(dates):
        counted, started = Asking(get), clock()
        index = counted(index_url(day))
        if index is None:
            done.append({"date": day.isoformat(), "index": "none", "requests": counted.asked})
            print(json.dumps(done[-1]), flush=True)
            continue
        named = filings(index)
        selected = [row for row in named if row.form in spec["forms"]] if "forms" in spec else named
        counts = {"units": 0, "missing": 0}
        files = fetched(spec, selected, counted, clock, once, counts, "date")

        stated = stamped(started, place)
        index_file = (f"index/form.{day:%Y%m%d}.idx", index)
        folder = next_folder(captures, source, day)
        if spec.get("index", "receipted") == "receipted":
            rows = capture_folders.write(captures, folder, chain((index_file,), files), stated)
            written = len(rows) - 1
        else:
            rows = capture_folders.write(captures, folder, files, stated, kept=[index_file])
            written = len(rows)
        done.append({"date": day.isoformat(), "index_lines": len(named), "selected": len(selected), "units": counts["units"], "files": written,
                     "missing": counts["missing"], "requests": counted.asked, **unreadable(source, captures, folder)})
        print(json.dumps(done[-1]), flush=True)
    return done


def unreadable(source: str, captures: str, folder: str) -> dict:
    """{"refused": how many of a completed local folder's documents its source cannot read}, each named on stderr; nothing where that is not checked."""
    refused = None if captures.startswith("s3://") else capture_reads.refused(source, Path(captures) / folder)
    for key, why in refused or []:
        print(f"REFUSED {folder}/{key}: {why}", file=sys.stderr, flush=True)
    return {} if refused is None else {"refused": len(refused)}


def from_zip(archive: zipfile.ZipFile) -> Get:
    """Answers a capture's requests from a provider's downloaded bulk file: the URL's last part names the member."""
    held = set(archive.namelist())

    def get(url: str) -> bytes | None:
        name = url.rsplit("/", 1)[1]
        return archive.read(name) if name in held else None

    return get


def capture_named(captures: str, ciks: list[int], get: Get, clock: Callable[[], datetime], *, source: str = DEFAULT_SOURCE,
                  bulk: bool = False) -> dict:
    """Capture the capture file's documents for each named company, once, into a `named-<yyyymmdd>` folder: a delivery the
    load reads and no captured date, for companies no captured day names. A company the SEC has no file for is counted."""
    spec = load_capture(source)
    if bulk:  # a bulk file holds the companies' own files, not the catalog a run fetches once
        spec = {**spec, "documents": [rule for rule in spec["documents"] if not rule.get("once")]}
    counted, started = Asking(get), clock()
    rows = [Filing(form="", cik=cik, path="") for cik in sorted(set(ciks))]
    counts = {"units": 0, "missing": 0}
    taken = set(capture_folders.located(captures).folders(spec["folder"])) | excepted(source)  # a local or s3 captures folder
    name, number = f"named-{started:%Y%m%d}", 1
    while name in taken:
        number += 1
        name = f"named-{started:%Y%m%d}-{number}"
    folder = f"{spec['folder']}/{name}"
    written = capture_folders.write(captures, folder, fetched(spec, rows, counted, clock, {}, counts, "named delivery"),
                                    stamped(started, 0))
    done = {"folder": folder, "companies": len(rows), "files": len(written), "missing": counts["missing"],
            "requests": counted.asked}
    print(json.dumps(done), flush=True)
    return done


def capture_listing(captures: str, deliveries: list[dict], get: Get, clock: Callable[[], datetime], *, source: str) -> list[dict]:
    """Capture each delivery of a listing capture into its folder, oldest first, and print its counts."""
    spec = load_capture(source)
    done = []
    for place, one in enumerate(deliveries):
        counted, started = Asking(get), clock()

        def files():
            for rule in spec["documents"]:
                for found in documents(rule, one, counted, started):
                    if found is None:
                        raise ValueError("A listed file has no response body; the delivery remains incomplete")
                    yield found

        rows = capture_folders.write(captures, f"{spec['folder']}/{one['name']}", files(), stamped(started, place))
        done.append({"delivery": one["name"], "files": len(rows), "requests": counted.asked})
        print(json.dumps(done[-1]), flush=True)
    return done


def prefixes(source: str = DEFAULT_SOURCE) -> list[str]:
    """The provider paths a capture file names: the fixed start of each URL, up to its first `{`."""
    spec = load_capture(source)
    urls = [rule["url"] for rule in spec["documents"]] + [rule["expand"]["url"] for rule in spec["documents"] if "expand" in rule]
    if "listing" in spec:
        return list(dict.fromkeys(url.split("{")[0] for url in [spec["listing"]["url"], *urls]))
    return [INDEX_PREFIX, *dict.fromkeys(url.split("{")[0] for url in urls)]


def hosts(source: str = DEFAULT_SOURCE) -> list[str]:
    """The hosts the capture file's provider answers on (`sources/providers.yaml`)."""
    from bezalel.rules import files

    name = load_capture(source)["provider"]
    registry = files.providers(files.sources_root() / files.PROVIDERS)
    if name not in registry:
        raise ValueError(f"sources/{source}/capture.yaml names no provider of sources/providers.yaml: {name}")
    return registry[name]["hosts"]


# Seconds waited before each new ask after the SEC's server failed or was busy (no answer, an empty one, 429 or 5xx): one such answer
# would otherwise leave a whole date to capture again. A refusal (403) or a missing file (404) is never asked again.
WAITS = (5, 15, 45, 120)


def passing(status: int | None) -> bool:
    return status is None or status == 429 or status >= 500


def sec_get(identity: str, rate: int, *, source: str = DEFAULT_SOURCE, before_request: Callable[[], None] = lambda: None,
            wait: Callable[[float], None] = time.sleep) -> Get:
    """A GET to the SEC through the platform's request code: an approved URL, the identity, at most `rate` a second; None
    for a 404."""

    approved, allowed = prefixes(source), hosts(source)

    def get(url: str) -> bytes | None:
        for seconds in (*WAITS, None):
            body = io.BytesIO()
            try:
                answer = transport.fetch(transport.approved_url(url, approved, allowed), identity, max_bytes=None,
                                         requests_per_second=rate, before_request=before_request, absent_ok=True, sink=body)
                if answer.status != 404 and not body.getvalue():  # it has the document and gave none of it
                    raise transport.Unanswered("The provider answered with an empty document")
            except transport.Unanswered as failed:
                if seconds is None or not passing(failed.status):
                    raise
                wait(seconds)
                continue
            return None if answer.status == 404 else body.getvalue()
    return get


def now() -> datetime:
    return datetime.now(timezone.utc)


def at_least_one(text: str) -> int:
    count = int(text)
    if count < 1:
        raise argparse.ArgumentTypeError(f"a whole number of one or more, not {count}")
    return count


def main_listing(args, spec: dict, progress: CaptureProgress | None) -> int:
    """A listing capture: one request for the listing, then each delivery it names that has no complete folder."""
    identity = os.environ.get("EDGAR_IDENTITY")
    if not identity:
        print(f"EDGAR_IDENTITY is not set: source {config_home() / 'edgar.env'} in your own terminal", file=sys.stderr)
        return 2
    get = sec_get(identity, args.rate, source=args.source, before_request=progress.request if progress else lambda: None)
    body = get(spec["listing"]["url"])
    if body is None:
        raise ValueError("The provider answered 404 for its listing")
    held = held_deliveries(args.captures, spec)
    deliveries = pending(held, listed(spec, body), args.since, args.until, args.max_dates)
    if args.checklist:
        print(json.dumps({"newest": held[-1] if held else None, "deliveries": [one["name"] for one in deliveries]}))
        return 0
    done = capture_listing(args.captures, deliveries, get, now, source=args.source)
    print(json.dumps({"total": {"deliveries": len(done), "files": sum(one["files"] for one in done),
                                "requests": sum(one["requests"] for one in done) + 1}}))
    return 0


def main_filing_list(args, spec: dict, progress: CaptureProgress | None) -> int:
    """One company's filings, from its captured list."""
    cik, chosen = listed_filings(args.filing_list, spec, args.since, args.until)
    if args.max_dates:
        raise ValueError("--max-dates bounds dates, not a filing list: bound it with --since and --until")
    if args.checklist:
        print(json.dumps({"selected": len(chosen), "from": chosen[0][0], "to": chosen[-1][0]}))
        return 0
    identity = os.environ.get("EDGAR_IDENTITY")
    if not identity:
        print(f"EDGAR_IDENTITY is not set: source {config_home() / 'edgar.env'} in your own terminal", file=sys.stderr)
        return 2
    get = sec_get(identity, args.rate, source=args.source, before_request=progress.request if progress else lambda: None)
    try:
        capture_filing_list(args.captures, args.filing_list, cik, [row for _, row in chosen], get, now, source=args.source)
    except FileExistsError as complete:  # the company's folder of today
        raise ValueError(str(complete)) from None
    return 0


def main_named(args, progress: CaptureProgress | None) -> int:
    ciks = [int(line) for line in args.ciks.read_text().split() if line.strip()]
    if args.checklist:
        print(json.dumps({"companies": len(set(ciks)), "requests_at_most": 0 if args.zip else len(set(ciks)) + 1}))
        return 0
    if args.zip:
        with zipfile.ZipFile(args.zip) as archive:
            # When the provider wrote the file, by its newest member: a copy of the file keeps this.
            observed = datetime(*max(member.date_time for member in archive.infolist()), tzinfo=NEW_YORK)
            capture_named(args.captures, ciks, from_zip(archive), lambda: observed, source=args.source, bulk=True)
        return 0
    identity = os.environ.get("EDGAR_IDENTITY")
    if not identity:
        print(f"EDGAR_IDENTITY is not set: source {config_home() / 'edgar.env'} in your own terminal", file=sys.stderr)
        return 2
    get = sec_get(identity, args.rate, source=args.source, before_request=progress.request if progress else lambda: None)
    capture_named(args.captures, ciks, get, now, source=args.source)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", default=DEFAULT_SOURCE, help="the source whose capture file to run (default: sec.company)")
    parser.add_argument("--checklist", action="store_true", help="print the dates it would capture and send no request")
    parser.add_argument("--captures", default=capture_folders.CAPTURES, required=not capture_folders.CAPTURES,
                        help="the captures place, a folder or s3://bucket/prefix (default: CAPTURES; one of them is given)")
    parser.add_argument("--since", type=date.fromisoformat,
                        help="the first date (default: the first captured; required when no daily folder exists)")
    parser.add_argument("--until", type=date.fromisoformat, help="the last date (default: the latest due)")
    parser.add_argument("--filing-list", type=Path, help="capture one company's filings that this submissions file lists")
    parser.add_argument("--ciks", type=Path,
                        help="capture these companies (a file, one CIK a line) into a named folder, not a date's")
    parser.add_argument("--zip", type=Path, help="with --ciks: read the companies' files from this downloaded bulk file")
    parser.add_argument("--max-dates", type=at_least_one, help="capture at most this many dates")
    parser.add_argument("--rate", type=int, default=9, choices=range(1, 10), metavar="1-9", help="requests a second (default 9)")
    args = parser.parse_args(argv)
    return run(args) if args.checklist else CaptureProgress(args.source).run(lambda progress: run(args, progress))


def run(args, progress: CaptureProgress | None = None) -> int:
    try:
        spec = load_capture(args.source)
        if args.zip and not args.ciks:
            raise ValueError("--zip goes with --ciks: the companies to take from the file")
        if args.filing_list:
            return main_filing_list(args, spec, progress)
        if args.ciks:
            return main_named(args, progress)
        if "listing" in spec:
            return main_listing(args, spec, progress)
        held = captured(args.captures, source=args.source)
        every = set(dated_folders(args.captures, args.source).values())
        dates = window(held, args.since, args.until, args.max_dates, now(), every - held)
    except ValueError as refused:
        print(refused, file=sys.stderr)
        return 2
    if args.checklist:
        print(json.dumps({"newest": max(held).isoformat() if held else None, "dates": [day.isoformat() for day in dates]}))
        return 0
    identity = os.environ.get("EDGAR_IDENTITY")
    if not identity:
        print(f"EDGAR_IDENTITY is not set: source {config_home() / 'edgar.env'} in your own terminal", file=sys.stderr)
        return 2
    get = sec_get(identity, args.rate, source=args.source, before_request=progress.request if progress else lambda: None)
    done = capture(args.captures, dates, get, now, source=args.source)
    total = {name: sum(one.get(name, 0) for one in done) for name in ("index_lines", "selected", "units", "files", "missing", "requests")}
    print(json.dumps({"total": {"dates": len(done), "without_index": sum("index" in one for one in done), **total}}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
