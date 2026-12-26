"""Fetch the filings a quarter's requests name (`filing_requests.py`) into the capture files a load reads, one after another.

    python fetch_filings.py --source S [--rate N] <captures>/<source>/<quarter> [<quarter folder> ...]

One process for one provider: the rate is its own, so every other capture of the provider running counts against the same limit.
A filing already held is not asked again, so a run again carries on. `receipts.jsonl` is written once, when a folder's pass
ends with every filing fetched or missing at the provider: a folder without it is not complete.
The request identity comes from EDGAR_IDENTITY and is never printed; stdout holds counts only."""

import argparse
import hashlib
import io
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capture_receipts  # noqa: E402
from bezalel.workers import provider_transport as transport  # noqa: E402
from bezalel.workers.provider_capture import _pack  # noqa: E402

WAITS = (5, 30, 120)


def local(uri: str) -> Path:
    return Path(unquote(urlparse(uri).path))  # the same file the capture worker writes for this address


def sec_get(source: str, identity: str, rate: int):
    """A GET through the platform's request code, held to the source's approved addresses; None for a 404."""
    from bezalel.rules import files

    feed = next(iter(files.source(source)["acquisition"]["feeds"].values()))
    provider = feed["provider"]  # the loader gives each feed its provider's hosts

    def get(url: str) -> bytes | None:
        for seconds in (*WAITS, None):
            body = io.BytesIO()
            try:
                answer = transport.fetch(transport.approved_url(url, feed["url_prefixes"], provider["hosts"]), identity,
                                         max_bytes=None, requests_per_second=rate, before_request=lambda: None, absent_ok=True, sink=body)
                if answer.status == 404:
                    return None
                if not body.getvalue():
                    raise transport.Unanswered("The provider answered with an empty document")
                return body.getvalue()
            except transport.Unanswered:
                if seconds is None:
                    raise
                time.sleep(seconds)

    return get


def fetch(folder: Path, source: str, get) -> dict:
    counts = {"fetched": 0, "held": 0, "missing": 0, "failed": 0}
    for manifest in sorted((folder / "manifests").glob("*.json")):
        for unit in json.loads(manifest.read_bytes())["units"]:
            held = local(unit["output"])
            held = held.with_name(held.name + ".capture.zip")
            if held.exists():
                counts["held"] += 1
                continue
            request = json.loads(local(unit["input"]["uri"]).read_bytes())
            try:
                data = get(request["url"])
            except transport.Unanswered:
                counts["failed"] += 1
                continue
            if data is None:
                counts["missing"] += 1
                continue
            metadata = {"version": 1, "source": source, "feed": request["feed"], "url": request["url"], "scope": request["scope"],
                        "status": 200, "bytes": len(data), "payload_sha256": hashlib.sha256(data).hexdigest(),
                        "captured_at": datetime.now(timezone.utc).isoformat()}
            held.parent.mkdir(parents=True, exist_ok=True)
            part = held.with_name(held.name + ".part")
            part.write_bytes(_pack(metadata, data))
            part.replace(held)  # a stopped run leaves no half file that reads as held
            counts["fetched"] += 1
    complete = not counts["failed"] and (counts["fetched"] or counts["held"])
    if complete and not (folder / capture_receipts.RECEIPTS).exists():  # written last, and never replaced
        capture_receipts.write(folder, "*.capture.zip")
    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--rate", type=int, default=4, choices=range(1, 10))
    parser.add_argument("folder", type=Path, nargs="+")
    args = parser.parse_args()
    identity = os.environ.get("EDGAR_IDENTITY", "")
    if "@" not in identity:
        raise SystemExit("EDGAR_IDENTITY is not set in the environment")
    get, failed = sec_get(args.source, identity, args.rate), 0
    for folder in args.folder:
        counts = fetch(folder.resolve(), args.source, get)
        failed += counts["failed"]
        print(json.dumps({"folder": folder.name, **counts}), flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
