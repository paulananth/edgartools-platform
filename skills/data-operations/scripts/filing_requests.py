"""Write the requests for a capture of filings' main documents, from the bulk submissions file alone. It sends nothing.

    python filing_requests.py --source S --feed F --forms 424B4 424B5 --since 2025-01-01 --until 2025-12-31 \
        --zip <submissions.zip> --captures <the captures place> [--rate N]

A filing's main document is named by the submissions list, not by the daily index. Each filing of the forms and dates gets one
request, in `<captures>/<source>/<yyyy>q<n>/requests/`, and each quarter one manifest of them in `manifests/`, which
`fetch_filings.py` fetches. Writing
again replaces the manifest; a quarter that holds receipts is complete and is left alone. A filing several companies list is asked once; one that names no
document is counted and left out. Write requests only for forms and dates the operator has permitted."""

import argparse
import hashlib
import json
import sys
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import quote

ARCHIVES = "https://www.sec.gov/Archives/edgar/data/"


def filings(archive: zipfile.ZipFile):
    """Each (cik, accession, filing date, form, main document) the bulk file lists, a company's older pages included."""
    for name in sorted(archive.namelist()):
        if not name.startswith("CIK"):
            continue
        body = json.loads(archive.read(name))
        listed = body if "accessionNumber" in body else body.get("filings", {}).get("recent", {})
        for row in zip(listed.get("accessionNumber", []), listed.get("filingDate", []), listed.get("form", []),
                       listed.get("primaryDocument", [])):
            yield (name[3:13], *row)


def stored(folder: Path, body: dict) -> dict:
    """Write `body` under its own hash; its reference."""
    text = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    digest = hashlib.sha256(text).hexdigest()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{digest}.json"
    path.write_bytes(text)
    return {"sha256": digest, "uri": path.resolve().as_uri()}


def write(zip_path: Path, forms: list[str], since: date, until: date, captures: Path, source: str, feed: str, rate: int,
          requested_at: str) -> dict:
    """The requests and manifests; {quarter: filings asked, "no_document": filings left out}."""
    wanted, chosen, unnamed = set(forms), {}, set()
    with zipfile.ZipFile(zip_path) as archive:
        for cik, accession, filed, form, document in filings(archive):
            if form not in wanted or not since.isoformat() <= filed <= until.isoformat() or accession in chosen:
                continue
            if document:
                chosen[accession] = (cik, filed, document)
            else:
                unnamed.add(accession)
    units: dict[str, list] = {}
    for accession, (cik, filed, document) in sorted(chosen.items()):
        quarter = f"{filed[:4]}q{(int(filed[5:7]) - 1) // 3 + 1}"
        if (captures.resolve() / source / quarter / "receipts.jsonl").exists():
            continue
        folder, compact = captures.resolve() / source / quarter, accession.replace("-", "")
        request = {"document": "main", "feed": feed, "version": 1, "requests_per_second": rate, "requested_at": requested_at,
                   "scope": {"accession_number": accession, "cik": cik},
                   "url": f"{ARCHIVES}{int(cik)}/{compact}/{quote(document)}"}
        output = f"{folder.as_uri()}/bronze/{feed}/sec/cik%3D{cik}/{compact}/receipt.json"
        units.setdefault(quarter, []).append({"cursor": {"offset": 0}, "input": stored(folder / "requests", request), "output": output,
                                              "keys": {"accession_number": accession, "cik": cik, "destination": output,
                                                       "feed": feed, "id": accession}})
    for quarter, found in units.items():
        for earlier in (captures / source / quarter / "manifests").glob("*.json"):
            earlier.unlink()
        stored(captures / source / quarter / "manifests", {"version": 1, "units": found})
    return {**{quarter: len(found) for quarter, found in sorted(units.items())}, "no_document": len(unnamed - set(chosen))}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--feed", required=True)
    parser.add_argument("--forms", required=True, nargs="+")
    parser.add_argument("--since", required=True, type=date.fromisoformat)
    parser.add_argument("--until", required=True, type=date.fromisoformat)
    parser.add_argument("--zip", required=True, type=Path)
    parser.add_argument("--captures", required=True)
    parser.add_argument("--rate", type=int, default=4, choices=range(1, 10), help="requests a second, all captures of the provider together stay under its limit")
    args = parser.parse_args()
    if "://" in args.captures:
        raise SystemExit("--captures is a folder on this machine; copy it to the captures place when it is complete")
    args.captures = Path(args.captures)
    print(json.dumps(write(args.zip, args.forms, args.since, args.until, args.captures, args.source, args.feed, args.rate,
                           datetime.now(timezone.utc).replace(microsecond=0).isoformat())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
