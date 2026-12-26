"""Fetch the filings a quarter's requests name (`filing_requests.py`) into the capture files a load reads, one after another.

    python fetch_filings.py --source S [--rate N] <captures>/<source>/<quarter> [<quarter folder> ...]

One process for one provider: the rate is its own, so every other capture of the provider running counts against the same limit.
A filing already held is not asked again, so a run again carries on. `receipts.jsonl` is written once, when a folder's pass
ends with every filing fetched or missing at the provider: a folder without it is not complete.
The request identity comes from EDGAR_IDENTITY and is never printed; stdout holds counts only."""

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capture_receipts  # noqa: E402
import sec_requests  # noqa: E402
from bezalel.workers import provider_transport as transport  # noqa: E402
from bezalel.workers.provider_capture import _pack  # noqa: E402

def local(uri: str) -> Path:
    return Path(unquote(urlparse(uri).path))  # the same file the capture worker writes for this address


def sec_get(source: str, identity: str, rate: int):
    """A GET held to the source's approved addresses, asked again and given up on as every SEC capture does."""
    from bezalel.rules import files

    feed = next(iter(files.source(source)["acquisition"]["feeds"].values()))
    hosts = feed["provider"]["hosts"]  # the loader gives each feed its provider's hosts
    limit = (feed.get("completeness") or {}).get("max_bytes")

    def get(url: str) -> bytes | None:
        data = sec_requests.get(url, identity, rate, feed["url_prefixes"], hosts)
        if data is not None and limit and len(data) > limit:
            raise ValueError("The document is over the feed's size limit")
        return data

    return get


def fetch(folder: Path, source: str, get) -> dict:
    counts = {"fetched": 0, "held": 0, "missing": 0, "failed": 0}
    in_a_row = 0
    absent = []
    receipts = folder / capture_receipts.RECEIPTS
    if receipts.exists():  # the folder is complete: a captured folder is never added to
        return {**counts, "held": len(receipts.read_text().splitlines())}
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
            except transport.Unanswered as error:
                in_a_row += 1
                if not sec_requests.passing(error.status) or in_a_row >= sec_requests.DOWN:
                    raise  # refused, or the provider is down: a run again carries on from what is held
                counts["failed"] += 1
                continue
            except ValueError:  # an address or a document the source does not take: the others are still fetched
                counts["failed"] += 1
                continue
            in_a_row = 0
            if data is None:
                counts["missing"] += 1
                absent.append({"url": request["url"], **request["scope"]})
                continue
            if not data.strip():  # the feed takes no empty document
                counts["failed"] += 1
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
    if complete:  # the receipts are written last: what the provider does not have is named beside them
        (folder / "missing.jsonl").write_text("".join(json.dumps(one, sort_keys=True) + "\n" for one in absent))
        capture_receipts.write(folder, "*.capture.zip")
    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--rate", type=int, default=4, choices=range(1, 10))
    parser.add_argument("folder", type=Path, nargs="+")
    args = parser.parse_args()
    if any("://" in str(folder) for folder in args.folder):
        raise SystemExit("A quarter folder is a folder on this machine; copy it to the captures place when it is complete")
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
