"""The Company target, its capture and its frozen inputs."""

import json
from pathlib import Path

from edgar_warehouse.mdm.target_manifest import write_manifest
from tests.support.memory_journal import MemoryJournal
from tests.support.sec_capture import CATALOG, address, catalog, document, key, write_capture


APPLE, MSFT, ACME = 320193, 789019, 42


PINS = {"capture_run": "capture-1", "catalog_run": "catalog-1", "observed_at": "2026-09-30T02:20:28+00:00",
        "as_of": "2026-09-29T15:00:00Z", "revision": 0}


def documents(changes=None):
    found = {
        APPLE: document(APPLE, "Apple Inc.", forms=("10-Q", "10-K", "10-K"), former=["APPLE COMPUTER INC"],
                        business=address(street="ONE APPLE PARK WAY", city="CUPERTINO", state="CA")),
        MSFT: document(MSFT, "MICROSOFT CORP", business=address(street="ONE MICROSOFT WAY", city="REDMOND",
                                                                 state="WA", zip_code="98052")),
        ACME: document(ACME, "ACME HOLDINGS PLC", business=address(street="1 KING ST", city="LONDON", state="X0",
                                                                    zip_code="EC2", country="UNITED KINGDOM",
                                                                    country_code="GB")),
    }
    return {**found, **(changes or {})}


CATALOG_ROWS = catalog((APPLE, "Apple Inc.", "AAPL", "Nasdaq"), (MSFT, "MICROSOFT CORP", "MSFT", "Nasdaq"),
                       (APPLE, "Apple Inc.", "AAPL", "Nasdaq"), (APPLE, "Apple Inc.", "APLE", "OTC"))


def company_capture(tmp_path, found, rows):
    return write_capture(tmp_path / "capture", found, rows)


def prepare(tmp_path, capture, ciks=(APPLE, MSFT, ACME), output="bundle", observed_at=None,
            load_mode="default", revision=PINS["revision"], force=False, journal=None):
    """The Company mastering target's input manifest, planned by the generic writer (ticket 177)."""
    folder, population = capture
    listed = tmp_path / f"documents-{output}.json"
    listed.write_text(json.dumps([key(c) for c in ciks] + [CATALOG]))
    report = write_manifest(
        source="sec.company", target="mastering", capture=str(folder), documents=str(listed),
        capture_run=PINS["capture_run"], output=str(tmp_path / output), as_of=PINS["as_of"], revision=revision,
        journal=journal or MemoryJournal(), force=force,
        facts={"capture_run": PINS["capture_run"], "catalog_run": PINS["catalog_run"],
               "observed_at": observed_at or PINS["observed_at"], "load_mode": load_mode})
    return report, Path(tmp_path / output)
