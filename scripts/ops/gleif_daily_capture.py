#!/usr/bin/env python3
"""Capture GLEIF's latest full golden copy, each of its files into its own publisher folder, which the GLEIF loads read.

    gleif_daily_capture.py --checklist    each file's newest daily folder and the listing it would ask; sends no request
    gleif_daily_capture.py           capture the latest publication's files whose folders are not complete already

GLEIF's publication listing names the latest full JSON golden copy of each file (`FILES`): its address, record count and
size. A file goes to `<its family>/daily-<yyyymmdd-hhmm>` (its publication time) under the captures folder (`CAPTURES` or
`--captures`: a folder, or s3://bucket/prefix), named as GLEIF names it, the one receipt of the folder, with the listing kept
beside it (`publication/`). `delivery.json` states the file's record count as `publication_count` and a revision of the
capture's start, so a later capture's records rank above an earlier one's, and above a forced load's before it. A file is
streamed to disk and written in parts, never held in memory, whatever its size. Before any is downloaded, each must have the
name of a full golden copy, which the GLEIF loads read; the file must then have the size the listing states. stdout holds
counts only.
"""
from __future__ import annotations

import argparse
import io
import json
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
# Each file by GLEIF's name for it, and the captured family that holds it: company records, relationships between them, and
# why an entity names no parent.
FILES = {"lei2": "gleif", "rr": "gleif.relationships", "repex": "gleif.reporting-exceptions"}
IDENTITY = "edgartools-platform"  # GLEIF asks no identity of a client: a generic name, never a person's

Get = Callable[[str], bytes]
Download = Callable[[str, Path, int], None]


def capture(captures: str, get: Get, download: Download, clock: Callable[[], datetime], *,
            downloaded: Callable[[int], None] | None = None) -> list[dict]:
    """The latest publication's files, each captured into its folder (or found complete already), as counts."""
    started = clock()
    listing = get(LISTING)
    stated = json.loads(listing)["data"]
    wanted = [_stated(kind, family, stated[kind]) for kind, family in FILES.items()]  # all checked before any is downloaded
    store = capture_folders.located(captures)
    found = []
    for folder, name, full in wanted:
        if capture_folders.RECEIPTS in store.files(folder):
            found.append({"folder": folder, "complete": True})
            continue
        with tempfile.TemporaryDirectory(prefix="gleif-") as work:
            path = Path(work) / name
            download(full["url"], path, full["size"])
            if path.stat().st_size != full["size"]:
                raise ValueError(f"{name} is {path.stat().st_size} bytes; the listing states {full['size']}")
            if downloaded is not None:
                downloaded(full["size"])
            capture_folders.write(captures, folder, [(name, path)],
                                  {"facts": {"publication_count": full["record_count"]}, "revision": capture_folders.revision(started)},
                                  kept=[("publication/latest.json", listing)])
        found.append({"folder": folder, "publication_count": full["record_count"], "bytes": full["size"]})
    return found


def _stated(kind: str, family: str, stated: dict) -> tuple[str, str, dict]:
    """The folder and the name of one file the listing states, and what it states of it."""
    full, published = stated["full_file"]["json"], datetime.fromisoformat(stated["publish_date"])
    name = PurePosixPath(urlparse(full["url"]).path).name
    if name != f"{published:%Y%m%d-%H%M}-gleif-goldencopy-{kind}-golden-copy.json.zip":
        raise ValueError(f"The listing names {name}, not the full {kind} golden copy of {published:%Y%m%d-%H%M}")
    if type(full["size"]) is not int or full["size"] < 1 or type(full["record_count"]) is not int or full["record_count"] < 0:
        raise ValueError(f"The listing states no whole size and record count for {name}")
    return f"{family}/daily-{published:%Y%m%d-%H%M}", name, full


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
    parser.add_argument("--checklist", action="store_true", help="print each file's newest daily folder and the listing; send no request")
    parser.add_argument("--captures", default=capture_folders.CAPTURES, required=not capture_folders.CAPTURES,
                        help="the captures place, a folder or s3://bucket/prefix (default: CAPTURES; one of them is given)")
    args = parser.parse_args(argv)
    if args.checklist:
        newest = {family: (capture_folders.complete(args.captures, f"{family}/daily-*") or [None])[-1] for family in FILES.values()}
        print(json.dumps({"newest": newest, "asks": LISTING}))
        return 0

    def run(progress: CaptureProgress) -> int:
        result = capture(args.captures, *gleif_requests(before_request=progress.request), lambda: datetime.now(timezone.utc),
                         downloaded=lambda size: progress.emit("file_downloaded", bytes=size))
        print(json.dumps(result))
        return 0

    return CaptureProgress("gleif").run(run)


if __name__ == "__main__":
    raise SystemExit(main())
