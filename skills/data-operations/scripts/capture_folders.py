"""The folders under the captures folder (`CAPTURES`: a folder on this disk, or `s3://bucket/prefix`).

A folder is complete when it holds `receipts.jsonl`: a load reads the files it names and no other. Beside it,
`delivery.json` holds what the capture states of its delivery, `{"facts": {...}, "revision": <integer>}`.

    complete(captures, "<source>/daily-*")                  the complete folders a pattern names, by name
    delivery(captures, folder)                               what a folder's `delivery.json` states, {} without one
    write(captures, folder, files, delivery)                 a new folder: every file, `delivery.json`, then the receipts
    revision(at, place)                                      a revision on the scale a forced load's is on
"""
from __future__ import annotations

import fnmatch
import functools
import hashlib
import json
import os
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Iterable

CAPTURES = os.environ.get("CAPTURES")  # given, never assumed: no machine holds the captures by default
RECEIPTS = "receipts.jsonl"
DELIVERY = "delivery.json"
BRONZE = "warehouse/bronze/"  # a receipt's bronze key is kept under `bronze/` in its folder
BLOCK = 1024 * 1024
DELIVERY_BYTES = 1024 * 1024
GLOB = frozenset("*?[")
READERS = 16  # folders read at once: a daily history is thousands of them, each its own request
PLACES = 5  # a revision's digits after its time's 14: every revision stays within a signed 64-bit integer


SECOND = 10**PLACES  # one second on the time scale


def on_time_scale(revision: int) -> bool:
    """Whether a revision is on the time scale (a time to the second, then its place), not a count in ones."""
    return revision >= 10**(13 + PLACES)


def revision(at: datetime, place: int = 0) -> int:
    """A revision on the time scale: `at` (UTC) to the second, then `place` in five digits. A forced load's revision and a
    capture's are both on it, so in the merge (which ranks a longer revision above a shorter one) the later ranks above."""
    if not 0 <= place < 10**PLACES:
        raise ValueError(f"A revision places {10**PLACES} deliveries at most, not {place + 1}")
    return int(f"{at.astimezone(timezone.utc):%Y%m%d%H%M%S}") * 10**PLACES + place


@functools.cache
def s3_client():
    """The S3 client a captures folder in S3 is read and written with, one a process (tests replace it)."""
    import boto3

    return boto3.client("s3")


class Disk:
    """A captures folder on this disk."""

    def __init__(self, root: Path):
        self.root = root

    def folders(self, parent: str) -> list[str]:
        where = self.root / parent
        return [path.name for path in where.iterdir() if path.is_dir()] if where.is_dir() else []

    def files(self, folder: str) -> set[str]:
        where = self.root / folder
        return {path.name for path in where.iterdir() if path.is_file()} if where.is_dir() else set()

    def read(self, relative: str, limit: int) -> bytes:
        with (self.root / relative).open("rb") as stream:
            data = stream.read(limit + 1)
        if len(data) > limit:
            raise ValueError(f"{relative} exceeds {limit} bytes")
        return data

    def staged(self, relative: str, data: bytes | Path) -> tuple[Path, str]:
        """The file written whole beside where it goes, under a name no reader takes."""
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(prefix=".writing-", dir=path.parent)
        with os.fdopen(descriptor, "wb") as stream:
            if isinstance(data, Path):
                with data.open("rb") as source:
                    shutil.copyfileobj(source, stream, BLOCK)
            else:
                stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        return path, temporary

    def put(self, relative: str, data: bytes | Path) -> None:
        path, temporary = self.staged(relative, data)
        os.replace(temporary, path)

    def create(self, relative: str, data: bytes) -> None:
        """Written only where nothing is: a link fails on an existing name, so two writers never both succeed."""
        path, temporary = self.staged(relative, data)
        try:
            os.link(temporary, path)
        finally:
            os.unlink(temporary)


class Bucket:
    """A captures folder in S3, listed a level at a time (`Delimiter='/'`), every page of it."""

    def __init__(self, bucket: str, prefix: str, client):
        self.bucket, self.prefix, self.client = bucket, prefix, client

    def key(self, relative: str) -> str:
        return f"{self.prefix}/{relative}" if self.prefix else relative

    def level(self, relative: str) -> tuple[list[str], list[str]]:
        """The folders and the files directly under `relative`, by name."""
        start = "".join(f"{part}/" for part in (self.prefix, relative) if part)
        folders, files, token = [], [], None
        while True:
            page = self.client.list_objects_v2(Bucket=self.bucket, Prefix=start, Delimiter="/",
                                               **({"ContinuationToken": token} if token else {}))
            folders += [entry["Prefix"][len(start):].rstrip("/") for entry in page.get("CommonPrefixes", [])]
            files += [entry["Key"][len(start):] for entry in page.get("Contents", [])]
            if not page.get("IsTruncated"):
                return folders, files
            token = page["NextContinuationToken"]

    def folders(self, parent: str) -> list[str]:
        return self.level(parent)[0]

    def files(self, folder: str) -> set[str]:
        return set(self.level(folder)[1])

    def read(self, relative: str, limit: int) -> bytes:
        body = self.client.get_object(Bucket=self.bucket, Key=self.key(relative))["Body"]
        try:
            data = body.read(limit + 1)
        finally:
            body.close()
        if len(data) > limit:
            raise ValueError(f"{relative} exceeds {limit} bytes")
        return data

    def put(self, relative: str, data: bytes | Path) -> None:
        if isinstance(data, Path):
            self.client.upload_file(str(data), self.bucket, self.key(relative))  # in parts: never held in memory
        else:
            self.client.put_object(Bucket=self.bucket, Key=self.key(relative), Body=data)

    def create(self, relative: str, data: bytes) -> None:
        """Written only where nothing is (`IfNoneMatch='*'`): S3 refuses the write when the object exists (412) or another
        conditional write of it is under way (409)."""
        try:
            self.client.put_object(Bucket=self.bucket, Key=self.key(relative), Body=data, IfNoneMatch="*")
        except Exception as refused:
            if getattr(refused, "response", {}).get("ResponseMetadata", {}).get("HTTPStatusCode") in (409, 412):
                raise FileExistsError(f"{relative} exists") from None
            raise


def located(captures: str | Path) -> Disk | Bucket:
    """The captures place a folder or s3://bucket/prefix names, read as named; a blank name names no place, never the
    working folder."""
    text = str(captures)
    if not text.strip():
        raise ValueError("The captures place is empty: name a folder or s3://bucket/prefix")
    if text.strip().startswith("s3://") and text != text.strip():
        raise ValueError("The captures place names a bucket with spaces around it: give s3://bucket/prefix alone")
    if text.startswith("s3://"):
        bucket, _, prefix = text[len("s3://"):].partition("/")
        return Bucket(bucket, prefix.strip("/"), s3_client())
    return Disk(Path(text).expanduser())


def split(pattern: str) -> tuple[str, str]:
    """A pattern's parent folder and the glob of its last part; refused unless the last part alone is a glob."""
    path = PurePosixPath(pattern) if isinstance(pattern, str) else None
    if (path is None or not pattern or pattern.startswith("/") or ".." in path.parts
            or any(GLOB & set(part) for part in path.parts[:-1]) or not GLOB & set(path.name)):
        raise ValueError(f"folders must be a folder under the captures folder whose last part is a pattern, not {pattern!r}")
    parent = str(path.parent)
    return ("" if parent == "." else parent), path.name


LISTED_BYTES = 64 * 1024**2  # the receipts file a load reads (`raw_capture.RECEIPTS_BYTES`)


def listed(captures: str | Path, folder: str) -> set[str]:
    """The file names a complete folder's receipts list: each receipt's key, and its last part."""
    keys = set()
    for line in located(captures).read(f"{folder}/{RECEIPTS}", LISTED_BYTES).decode("utf-8").splitlines():
        row = json.loads(line)
        key = row["key"] if "key" in row else row.get("file", "")
        keys |= {key, key.rsplit("/", 1)[-1]}
    return keys - {""}


def complete(captures: str | Path, pattern: str) -> list[str]:
    """Each complete folder `pattern` names (`<parent>/<glob of the last part>`), sorted by name, as `<parent>/<name>`."""
    parent, glob = split(pattern)
    store = located(captures)
    named = sorted(name for name in store.folders(parent) if fnmatch.fnmatchcase(name, glob))
    found = [f"{parent}/{name}" if parent else name for name in named]
    with ThreadPoolExecutor(READERS) as readers:
        return [folder for folder, files in zip(found, readers.map(store.files, found), strict=True) if RECEIPTS in files]


def delivery(captures: str | Path, folder: str) -> dict:
    """What a folder's `delivery.json` states of its delivery (`facts`, `revision`), or {} when it holds none."""
    store = located(captures)
    if DELIVERY not in store.files(folder):
        return {}
    return checked(json.loads(store.read(f"{folder}/{DELIVERY}", DELIVERY_BYTES)), folder)


def checked(stated, folder: str) -> dict:
    if not isinstance(stated, dict) or set(stated) - {"facts", "revision"} or not isinstance(stated.get("facts", {}), dict):
        raise ValueError(f"{folder}/{DELIVERY} states only `facts` (an object) and `revision`")
    if "revision" in stated and (type(stated["revision"]) is not int or not 0 <= stated["revision"] < 2**63):
        raise ValueError(f"{folder}/{DELIVERY}: a revision is a whole number of zero or more, not {stated['revision']!r}")
    return stated


def inside(key: str) -> str:
    """Where a file is kept in its folder: a bronze key under `bronze/`, any other as it is (as a load reads it)."""
    relative = "bronze/" + key[len(BRONZE):] if isinstance(key, str) and key.startswith(BRONZE) else key
    path = PurePosixPath(relative) if isinstance(relative, str) else None
    if path is None or not relative or relative.startswith("/") or ".." in path.parts or relative in (RECEIPTS, DELIVERY):
        raise ValueError(f"A file is kept inside its folder, never as its receipts or delivery: {key!r}")
    return relative


def measured(data: bytes | Path) -> tuple[int, str]:
    if not isinstance(data, Path):
        return len(data), hashlib.sha256(data).hexdigest()
    sha, size = hashlib.sha256(), 0
    with data.open("rb") as stream:
        for block in iter(lambda: stream.read(BLOCK), b""):
            sha.update(block)
            size += len(block)
    return size, sha.hexdigest()


def write(captures: str | Path, folder: str, files: Iterable[tuple[str, bytes | Path]], delivery: dict,
          kept: Iterable[tuple[str, bytes]] = ()) -> list[dict]:
    """Write a new capture folder: each file (its key, and its bytes or a file on this disk) as it comes, the `kept` files
    no receipt names, `delivery.json`, and `receipts.jsonl` last, one row a file (`bytes`, `key`, `sha256`) sorted by key.
    A complete folder is refused, and so is one whose receipts another capture writes meanwhile: receipts are never
    replaced. A folder a stopped capture left without receipts is no capture yet, and its files are written over."""
    store = located(captures)
    if RECEIPTS in store.files(folder):
        raise FileExistsError(f"{folder} is complete: a capture's receipts are never replaced")
    checked(delivery, folder)
    rows: dict[str, dict] = {}
    for key, data in files:
        relative = inside(key)
        if key in rows:
            raise ValueError(f"{key} is written twice")
        size, sha = measured(data)
        store.put(f"{folder}/{relative}", data)
        rows[key] = {"bytes": size, "key": key, "sha256": sha}
    if not rows:
        raise ValueError(f"{folder}: a capture with no file")
    for relative, data in kept:
        store.put(f"{folder}/{inside(relative)}", data)
    store.put(f"{folder}/{DELIVERY}", json.dumps(delivery, sort_keys=True).encode())
    receipts = [rows[key] for key in sorted(rows)]
    try:
        store.create(f"{folder}/{RECEIPTS}", "".join(json.dumps(row, sort_keys=True) + "\n" for row in receipts).encode())
    except FileExistsError:
        raise FileExistsError(f"{folder} was completed by another capture meanwhile: its receipts are never replaced") from None
    return receipts
