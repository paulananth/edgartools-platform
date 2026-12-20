#!/usr/bin/env python3
"""Capture GLEIF's latest full Level 1 golden copy into its own publisher folder, which the GLEIF load reads.

    gleif_daily_capture.py --checklist    the newest daily folder and the listing it would ask; sends no request
    gleif_daily_capture.py           capture the latest publication, unless its folder is complete already

GLEIF's publication listing names the latest full JSON golden copy: its address, record count and size. The file goes to
`gleif/daily-<yyyymmdd-hhmm>` (its publication time) under the captures folder (`CAPTURES` or `--captures`: a folder, or
s3://bucket/prefix), named as GLEIF names it, the one receipt of the folder, with the listing kept beside it
(`publication/`). `delivery.json` states the record count as `publication_count` and a revision of the capture's start, so
a later capture's records rank above an earlier one's, and above a forced load's before it. The file is streamed to disk and written in parts, never held
in memory, whatever its size. Before it is downloaded, its name must be one the GLEIF load reads
(`sources/gleif/source.yaml`); the file must then have the size the listing states. stdout holds counts only.
"""
from __future__ import annotations

import argparse
import fnmatch
import io
import json
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Callable
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/data-operations/scripts"))  # capture_folders
import capture_folders  # noqa: E402
from capture_progress import CaptureProgress  # noqa: E402

LISTING = "https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest"
FOLDERS = "gleif/daily-*"
IDENTITY = "edgartools-platform"  # GLEIF asks no identity of a client: a generic name, never a person's

Get = Callable[[str], bytes]
Download = Callable[[str, Path, int], None]


def full_file_names() -> tuple[str, re.Pattern]:
    """The files the GLEIF load reads as one full publication: its `files` glob and its `full_filename` pattern."""
    from bezalel.rules import files

    for step in files.source("gleif")["bookkeeping"]["targets"]["mastering"].get("preparation", []):
        options = step.get("options") or {}
        if "full_filename" in options:
            return options["files"], re.compile(options["full_filename"])
    raise ValueError("The GLEIF load declares no full-publication file name")


def capture(captures: str, get: Get, download: Download, clock: Callable[[], datetime], *,
            downloaded: Callable[[int], None] | None = None) -> dict:
    """The latest publication captured into its folder (or found complete already), as counts."""
    started = clock()
    listing = get(LISTING)
    stated = json.loads(listing)["data"]["lei2"]
    full = stated["full_file"]["json"]
    published = datetime.fromisoformat(stated["publish_date"])
    folder = f"gleif/daily-{published:%Y%m%d-%H%M}"
    if capture_folders.RECEIPTS in capture_folders.located(captures).files(folder):
        return {"folder": folder, "complete": True, "requests": 1}
    name = PurePosixPath(urlparse(full["url"]).path).name
    glob, pattern = full_file_names()
    if not (fnmatch.fnmatchcase(name, glob) and pattern.fullmatch(name)):
        raise ValueError(f"The listing names {name}, not a full golden copy the GLEIF load reads ({pattern.pattern})")
    size, count = full["size"], full["record_count"]
    if type(size) is not int or size < 1 or type(count) is not int or count < 0:
        raise ValueError("The listing states no whole size and record count for the full golden copy")
    with tempfile.TemporaryDirectory(prefix="gleif-") as work:
        path = Path(work) / name
        download(full["url"], path, size)
        if path.stat().st_size != size:
            raise ValueError(f"{name} is {path.stat().st_size} bytes; the listing states {size}")
        if downloaded is not None:
            downloaded(size)
        capture_folders.write(captures, folder, [(name, path)],
                              {"facts": {"publication_count": count}, "revision": capture_folders.revision(started)},
                              kept=[("publication/latest.json", listing)])
    return {"folder": folder, "publication_count": count, "bytes": size, "requests": 2}


def gleif_requests(*, before_request: Callable[[], None] = lambda: None) -> tuple[Get, Download]:
    """A GET of the listing and a streamed download, through the platform's request code, to URLs the GLEIF golden copy
    feed approves."""
    from bezalel.rules import files
    from bezalel.workers import provider_transport as transport

    feed = files.source("gleif")["acquisition"]["feeds"]["golden_copy"]

    def approved(url: str) -> str:
        return transport.approved_url(url, feed["url_prefixes"], feed["provider"]["hosts"])

    def get(url: str) -> bytes:
        body = io.BytesIO()
        transport.fetch(approved(url), IDENTITY, max_bytes=None, requests_per_second=1, before_request=before_request, sink=body)
        return body.getvalue()

    def download(url: str, path: Path, size: int) -> None:
        address = approved(url)
        with path.open("wb") as sink:
            transport.fetch(address, IDENTITY, max_bytes=size, requests_per_second=1, before_request=before_request, sink=sink)
    return get, download


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--checklist", action="store_true", help="print the newest daily folder and the listing; send no request")
    parser.add_argument("--captures", default=capture_folders.CAPTURES, required=not capture_folders.CAPTURES,
                        help="the captures place, a folder or s3://bucket/prefix (default: CAPTURES; one of them is given)")
    args = parser.parse_args(argv)
    if args.checklist:
        found = capture_folders.complete(args.captures, FOLDERS)
        print(json.dumps({"newest": found[-1] if found else None, "asks": LISTING}))
        return 0

    def run(progress: CaptureProgress) -> int:
        result = capture(args.captures, *gleif_requests(before_request=progress.request), lambda: datetime.now(timezone.utc),
                         downloaded=lambda size: progress.emit("file_downloaded", bytes=size))
        print(json.dumps(result))
        return 0

    return CaptureProgress("gleif").run(run)


if __name__ == "__main__":
    raise SystemExit(main())
