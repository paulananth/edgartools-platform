#!/usr/bin/env python3
"""Read every document of a capture as the load will, before the load: name each one the source's contract refuses.

    PYTHONPATH=. .venv/bin/python <this file> --source <source> [--workers N] <capture folder> [<capture folder> ...]

Run from a checkout with the rules assembled. Takes the documents the source's `pass` takes, from each folder's receipts, and reads each with
the source engine. Writes nothing and reaches no store. Exit 0 when every document is read, 1 when one is refused, 2 when nothing was checked.
"""
from __future__ import annotations

import argparse
import fnmatch
import functools
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path


@functools.cache
def engine_of(source: str):
    from bezalel.rules import files, source_engine

    contract = files.source(source)
    return contract, source_engine.SourceEngine(contract)


def refusal(source: str, folder: Path, key: str) -> str | None:
    """Why the source refuses this document, or None when it reads it. One that is gone or in no folder it names is refused too."""
    from bezalel.mdm import raw_capture, read_units
    from bezalel.rules.source_engine import SourceRejected

    contract, engine = engine_of(source)
    try:
        context = {name: read_units.fill(template, key) for name, template in (contract["pass"].get("context") or {}).items()}
        engine.read(raw_capture.path(folder, key).read_bytes(), context=context)
    except SourceRejected as error:
        return str(error)
    except (OSError, ValueError) as error:
        return type(error).__name__
    return None


def documents(source: str, folder: Path) -> list[str]:
    """The captured documents the source takes; one its inputs set aside is named and left out, as a load does."""
    from bezalel.mdm import raw_capture
    from bezalel.rules import loading

    _, receipts = raw_capture.receipts(folder)
    aside = loading.set_aside(source)
    taken = sorted(key for key in receipts if fnmatch.fnmatchcase(key, engine_of(source)[0]["pass"].get("files", "*")))
    for key in taken:
        if receipts[key] in aside:
            print(f"SET ASIDE {folder.name}/{key}: {aside[receipts[key]]}", file=sys.stderr, flush=True)
    return [key for key in taken if receipts[key] not in aside]


def unchecked(contract: dict) -> str | None:
    """Why a source's documents cannot be read one by one here, or None."""
    read, taken = contract.get("read") or {}, contract.get("pass")
    if not read or not taken:
        return "it declares no `read` and `pass` of its own"
    if read.get("stream") or read.get("format") not in ("xml", "json"):
        return "its files are read as a stream or a table, not one document at a time"
    if "lookup" in str(read) or any(isinstance(each, dict) and "fact" in each for each in (taken.get("context") or {}).values()):
        return "its reading needs what a run supplies"
    return None


def refused(source: str, folder: Path) -> list[tuple[str, str]] | None:
    """(document, why) for each one of a captured folder its source refuses; None when the source is not checked this way."""
    from bezalel.rules import files

    if unchecked(files.source(source)):
        return None
    return [(key, why) for key in documents(source, folder) if (why := refusal(source, folder, key))]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", required=True)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("folders", nargs="+", type=Path, metavar="FOLDER")
    args = parser.parse_args(argv)
    from bezalel.rules import files

    if why := unchecked(files.source(args.source)):
        print(f"NOT CHECKED {args.source}: {why}")
        return 2
    try:
        work = [(folder, key) for folder in args.folders for key in documents(args.source, folder)]
    except (OSError, ValueError, KeyError) as error:
        print(f"NOT CHECKED {args.source}: a folder's receipts cannot be read ({type(error).__name__})")
        return 2
    if not work:
        print(f"NOT CHECKED {args.source}: no document of it in these folders")
        return 2
    count = 0
    with ProcessPoolExecutor(args.workers) as pool:
        found = pool.map(refusal, [args.source] * len(work), *zip(*work), chunksize=50)
        for (folder, key), why in zip(work, found):
            if why:
                count += 1
                print(f"REFUSED {folder.name}/{key}: {why}", flush=True)
    print(f"{len(work) - count} of {len(work)} documents read, {count} refused")
    return 1 if count else 0


if __name__ == "__main__":
    sys.exit(main())
