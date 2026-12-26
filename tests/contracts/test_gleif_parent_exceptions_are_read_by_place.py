"""One GLEIF reporting exception lands a row for each reason it gives, a repeated reason included, keyed by its place; invented
records only."""
import io
import json
import re
import zipfile

import pytest

from bezalel.rules import files
from bezalel.rules.source_engine import SourceEngine, SourceRejected

PUBLISHED = "2026-01-02T00:00:00Z"


def read(record: dict) -> dict:
    spec = files.load(files.INSTALL / "sources" / "gleif" / "exceptions.yaml")
    engine = SourceEngine({**spec, "read": {name: value for name, value in spec["read"].items() if name != "stream"}})
    return engine.read(json.dumps(record).encode(),
                       context={"source_index": 0, "publication_count": 1, "published": PUBLISHED}).tables


def test_each_reason_and_reference_is_a_row_at_its_place_in_the_record():
    tables = read({"LEI": {"$": "ZZZZ00INVENTED000156"}, "ExceptionCategory": {"$": "DIRECT_ACCOUNTING_CONSOLIDATION_PARENT"},
                   "ExceptionReason": [{"$": "NO_LEI"}, {"$": "NON_PUBLIC"}, {"$": "NO_LEI"}],
                   "ExceptionReference": [{"$": "invented note"}], "Extension": {"gleif:Deletion": None}})

    shared = {"lei": "ZZZZ00INVENTED000156", "category": "DIRECT_ACCOUNTING_CONSOLIDATION_PARENT", "published": PUBLISHED}
    assert [(row["position"], row["reason"]) for row in tables["parent_exception"]] == [(1, "NO_LEI"), (2, "NON_PUBLIC"), (3, "NO_LEI")]
    assert tables["parent_exception_reference"] == [{**shared, "position": 1, "reference": "invented note"}]


def test_a_record_with_no_reference_lands_no_reference_row():
    tables = read({"LEI": {"$": "ZZZZ00INVENTED000156"}, "ExceptionCategory": {"$": "ULTIMATE_ACCOUNTING_CONSOLIDATION_PARENT"},
                   "ExceptionReason": [{"$": "NATURAL_PERSONS"}]})

    assert len(tables["parent_exception"]) == 1
    assert tables["parent_exception_reference"] == []


RECORD = {"LEI": {"$": "ZZZZ00INVENTED000156"}, "ExceptionCategory": {"$": "DIRECT_ACCOUNTING_CONSOLIDATION_PARENT"},
          "ExceptionReason": [{"$": "NO_LEI"}]}


@pytest.mark.parametrize("extension", [{"gleif:Deletion": {"$": "true"}}, "deleted"])
def test_a_record_marked_deleted_refuses_the_file(extension):
    with pytest.raises(SourceRejected, match="gleif_deletion_flag"):
        read({**RECORD, "Extension": extension})


@pytest.mark.parametrize("reasons", [{}, {"ExceptionReason": []}])
def test_a_record_with_no_reason_refuses_the_file(reasons):
    record = {name: value for name, value in RECORD.items() if name != "ExceptionReason"}
    with pytest.raises(SourceRejected, match="missing_exception_reason"):
        read({**record, **reasons})


def test_the_published_zip_is_read_record_by_record_from_its_wrapper():
    spec = files.load(files.INSTALL / "sources" / "gleif" / "exceptions.yaml")
    stream = spec["read"]["stream"]
    engine = SourceEngine({**spec, "read": {name: value for name, value in spec["read"].items() if name != "stream"}})
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as archive:
        archive.writestr("invented.json", json.dumps({"exceptions": [RECORD, RECORD]}))
    rows = []
    with zipfile.ZipFile(packed) as archive, archive.open("invented.json") as document:
        report = engine.stream_json_array(
            document, wrapper=stream["wrapper"], on_reading=lambda reading, _: rows.extend(reading.tables["parent_exception"]),
            max_bytes=1 << 20, max_record=stream["max_record"], max_records=stream["max_records"],
            context={"publication_count": 2, "published": PUBLISHED}, ordinal_context=stream["ordinal_context"])

    assert report["record_count"] == 2
    assert [row["reason"] for row in rows] == ["NO_LEI", "NO_LEI"]


def test_the_load_takes_the_publications_date_from_the_file_name():
    target = files.source("gleif")["bookkeeping"]["targets"]["parent-exceptions"]
    found = re.search(target["delivered"]["key"], "captures/20260102-0800-gleif-goldencopy-repex-golden-copy.json.zip")

    assert found.group("year", "month", "day") == ("2026", "01", "02")
    assert not re.search(target["delivered"]["key"], "captures/20260102-0800-gleif-goldencopy-rr-golden-copy.json.zip")
