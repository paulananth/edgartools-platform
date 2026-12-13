"""Content-addressed control manifests; exact file/S3 bytes, no discovery on resume."""
from __future__ import annotations

import hashlib
import io
import json
import math
import os
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote, urlparse

from .config import Blocked, canonical, reference

# S3 objects fetched at once. In region one small read waits about 50 ms alone and about 3 ms among 32, so tens of
# thousands read one at a time take an hour.
READERS = 32
# What is held fetched ahead: no object over the first bound, no group over the second. Any other is read, or streamed,
# when its turn comes.
AHEAD_BYTES = 8 * 1024**2
AHEAD_GROUP_BYTES = 64 * 1024**2


@lru_cache(maxsize=None)
def _client(process: int):
    """One S3 client a process, shared by its artifact stores: making one, and its first connection, costs many reads, and
    a step of one-file units reads through a store of its own each. Keyed by the process, since a forked one must not
    share its parent's connections."""
    import boto3
    from botocore.config import Config
    return boto3.client("s3", config=Config(max_pool_connections=READERS))


def json_value(data: bytes):
    """Strict JSON for control documents and bounded source records alike."""
    def pairs(entries):
        value = {}
        for key, item in entries:
            if key in value:
                raise ValueError("duplicate JSON key")
            value[key] = item
        return value

    def invalid_constant(value):
        raise ValueError(f"Non-JSON constant {value}")

    def finite_float(value):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("JSON number exceeds finite float range")
        return number

    return json.loads(data, object_pairs_hook=pairs, parse_constant=invalid_constant,
                      parse_float=finite_float)


def _read_bounded(stream, max_bytes: int, size: int | None = None) -> bytes:
    if size is not None:
        if size > max_bytes:
            raise Blocked("Control document exceeds its bounded size")
        data = stream.read(size + 1)
        if len(data) != size:
            raise Blocked("Artifact changed or ended while being read")
        return data

    data = bytearray()
    while len(data) <= max_bytes:
        chunk = stream.read(min(1024**2, max_bytes + 1 - len(data)))
        if not chunk:
            return bytes(data)
        data.extend(chunk)
        if len(data) > max_bytes:
            raise Blocked("Control document exceeds its bounded size")
    return bytes(data)


class _Room:
    """The bytes a group may still hold, shared by the threads that fetch it."""

    def __init__(self, size: int):
        self.left, self.lock = size, threading.Lock()

    def take(self, size: int) -> bool:
        with self.lock:
            if size > self.left:
                return False
            self.left -= size
            return True


def _mapped(uri: str) -> str:
    """Where a document is kept: `BOOKKEEPING_ARTIFACT_MAP` (`<address prefix>=<place it is kept under>`) says the documents a task
    wrote under its own disk are kept in an object store, so a reader elsewhere finds them there."""
    prefix, found, kept = (os.environ.get("BOOKKEEPING_ARTIFACT_MAP") or "").partition("=")
    return kept + uri[len(prefix):] if found and uri.startswith(prefix + "/") else uri


class Artifacts:
    def __init__(self, s3=None):
        self._s3 = s3
        self._ahead: dict[str, bytes] = {}  # fetched ahead and not yet read

    @property
    def s3(self):
        if self._s3 is None:
            self._s3 = _client(os.getpid())
        return self._s3

    def ahead(self, items, uri):
        """`items` in order, in groups of READERS. Before a group is handed out, the S3 objects `uri(item)` names are
        fetched together; the next read or stream of one takes it from here. A local file is not fetched ahead, and a
        fetch that fails is left to its read, which says why."""
        items = list(items)
        for start in range(0, len(items), READERS):
            group = items[start:start + READERS]
            wanted = [name for name in dict.fromkeys(map(uri, group)) if name.startswith("s3://")]
            try:
                if wanted:
                    _ = self.s3  # made once, before the threads share it
                    room = _Room(AHEAD_GROUP_BYTES)
                    with ThreadPoolExecutor(READERS) as pool:
                        for name, data in zip(wanted, pool.map(lambda name: self._small(name, room), wanted)):
                            if data is not None:
                                self._ahead[name] = data
                yield group
            finally:
                for name in wanted:
                    self._ahead.pop(name, None)

    def _object(self, uri: str):
        location = urlparse(uri)
        return self.s3.get_object(Bucket=location.netloc, Key=location.path.lstrip("/"))

    def _small(self, uri: str, room: "_Room") -> bytes | None:
        try:
            response = self._object(uri)
            stream = response["Body"]
            try:
                size = response.get("ContentLength")
                fits = type(size) is int and 0 <= size <= AHEAD_BYTES and room.take(size)
                return stream.read() if fits else None
            finally:
                stream.close()
        except Exception:  # noqa: BLE001  its own read raises it
            return None

    def read(self, uri: str, *, max_bytes: int | None = None) -> bytes:
        uri = _mapped(uri)
        location = urlparse(uri)
        try:
            if location.scheme == "s3":
                held = self._ahead.pop(uri, None)
                response = ({"Body": io.BytesIO(held), "ContentLength": len(held)} if held is not None
                            else self._object(uri))
                stream = response["Body"]
                try:
                    if max_bytes is None:
                        data = stream.read()
                    else:
                        size = response.get("ContentLength")
                        if type(size) is not int or size < 0:
                            size = None
                        data = _read_bounded(stream, max_bytes, size)
                finally:
                    stream.close()
                if max_bytes is not None and len(data) > max_bytes:
                    raise Blocked("Control document exceeds its bounded size")
                return data
            if location.scheme == "file" and location.netloc in ("", "localhost"):
                with Path(unquote(location.path)).open("rb") as stream:
                    if max_bytes is None:
                        data = stream.read()
                    else:
                        size = os.fstat(stream.fileno()).st_size
                        data = _read_bounded(stream, max_bytes, size)
                if max_bytes is not None and len(data) > max_bytes:
                    raise Blocked("Control document exceeds its bounded size")
                return data
        except Exception as exc:
            raise Blocked(f"Artifact missing or unreadable: {uri}") from exc
        raise Blocked("Artifact URI must be file:// (offline) or s3:// (AWS)")

    def verified(self, ref: dict, *, max_bytes: int | None = None) -> bytes:
        reference(ref)
        data = self.read(ref["uri"], max_bytes=max_bytes)
        if hashlib.sha256(data).hexdigest() != ref["sha256"]:
            raise Blocked(f"Artifact hash mismatch: {ref['uri']}")
        return data

    @contextmanager
    def verified_stream(self, ref: dict, *, max_bytes: int | None = None):
        """Yield a private, hash-verified snapshot with bounded memory.

        Authentication completes before the consumer can read any bytes.
        The snapshot prevents a mutable source from changing between hash
        verification and parsing. It holds the whole file on disk, or at most
        max_bytes where the caller names one.
        """
        reference(ref)
        if max_bytes is not None and (type(max_bytes) is not int or not 1 <= max_bytes <= 2**63 - 1):
            raise Blocked("Stream snapshot requires a positive signed byte bound")
        ref = {**ref, "uri": _mapped(ref["uri"])}
        location = urlparse(ref["uri"])
        with tempfile.TemporaryFile(mode="w+b") as snapshot:
            try:
                if location.scheme == "s3":
                    held = self._ahead.pop(ref["uri"], None)
                    source = io.BytesIO(held) if held is not None else self._object(ref["uri"])["Body"]
                elif location.scheme == "file" and location.netloc in ("", "localhost"):
                    source = Path(unquote(location.path)).open("rb")
                else:
                    raise Blocked("Artifact URI must be file:// (offline) or s3:// (AWS)")
                checksum, size = hashlib.sha256(), 0
                try:
                    while True:
                        requested = 65536 if max_bytes is None else min(65536, max_bytes - size + 1)
                        chunk = source.read(requested)
                        if not isinstance(chunk, bytes) or len(chunk) > requested:
                            raise Blocked("Artifact stream violated its bounded read contract")
                        if not chunk:
                            break
                        size += len(chunk)
                        if max_bytes is not None and size > max_bytes:
                            raise Blocked("Artifact exceeds its bounded snapshot size")
                        snapshot.write(chunk)
                        checksum.update(chunk)
                finally:
                    source.close()
                if checksum.hexdigest() != ref["sha256"]:
                    raise Blocked(f"Artifact hash mismatch: {ref['uri']}")
                snapshot.seek(0)
            except Blocked:
                raise
            except Exception as exc:
                raise Blocked(f"Artifact missing or unreadable: {ref['uri']}") from exc
            yield snapshot

    def json(self, ref: dict) -> dict:
        try:
            value = json_value(self.verified(ref, max_bytes=32 * 1024**2))
            if not isinstance(value, dict):
                raise ValueError("not a document")
            return value
        except (ValueError, UnicodeError) as exc:
            raise Blocked("Corrupt control document") from exc

    @staticmethod
    def address(root: str, value: dict) -> dict:
        """Where `put` stores a document: named by its canonical bytes' sha256 under `root`."""
        sha = hashlib.sha256(canonical(value).encode()).hexdigest()
        return {"uri": f"{root.rstrip('/')}/{sha}.json", "sha256": sha}

    def put(self, root: str, value: dict) -> dict:
        return self.put_bytes(self.address(root, value)["uri"], canonical(value).encode())

    def put_bytes(self, uri: str, data: bytes) -> dict:
        """Immutable output: a conflicting existing object is never overwritten."""
        sha = hashlib.sha256(data).hexdigest()
        location = urlparse(uri)
        if location.scheme == "file" and not location.netloc:
            path = Path(unquote(location.path))
            path.parent.mkdir(parents=True, exist_ok=True)
            descriptor, temporary = tempfile.mkstemp(prefix=".bookkeeping-", dir=path.parent)
            try:
                with os.fdopen(descriptor, "wb") as stream:
                    stream.write(data)
                    stream.flush()
                    os.fsync(stream.fileno())
                try:
                    os.link(temporary, path)
                except FileExistsError:
                    pass
                directory = os.open(path.parent, os.O_RDONLY)
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
            finally:
                os.unlink(temporary)
        elif location.scheme == "s3":
            try:
                self.s3.put_object(Bucket=location.netloc, Key=location.path.lstrip("/"), Body=data, IfNoneMatch="*")
            except Exception as exc:
                if getattr(exc, "response", {}).get("ResponseMetadata", {}).get("HTTPStatusCode") != 412:
                    raise
        else:
            raise Blocked("Unsupported manifest store")
        ref = {"uri": uri, "sha256": sha}
        self.verified(ref)
        return ref
