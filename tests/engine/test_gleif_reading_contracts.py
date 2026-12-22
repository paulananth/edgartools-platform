"""The two GLEIF readings a load runs: every company record as filed, and only the records that state a parent company."""
import io
import json
import zipfile

import pytest

from bezalel.bookkeeping.clean.artifacts import Artifacts
from bezalel.rules import files
from bezalel.workers import source_read
from tests.engine.test_source_stream_worker import task

COMPANIES = [{"LEI": {"$": lei}, "Evidence": {"$": "keep"}} for lei in ("outside", "5493001KJTIIGC8Y1R12", "outside")]


def link(kind):
    return {"RelationshipRecord": {"Relationship": {"RelationshipType": {"$": kind}}}}


LINKS = [link("IS_FUND-MANAGED_BY"), link("IS_DIRECTLY_CONSOLIDATED_BY"), link("IS_SUBFUND_OF"),
         link("IS_ULTIMATELY_CONSOLIDATED_BY")]


@pytest.mark.parametrize("reading,wrapper,table,filed,kept", [
    ("level1-json.yaml", "records", "level1", COMPANIES, [1, 2, 3]),
    ("parent-links.yaml", "relations", "relationships", LINKS, [2, 4]),
])
def test_a_reading_keeps_each_record_as_filed_with_its_place_in_the_file(tmp_path, reading, wrapper, table, filed, kept):
    store, rules, body = Artifacts(), files.load(files.sources_root() / "gleif" / reading), io.BytesIO()
    with zipfile.ZipFile(body, "w", compression=zipfile.ZIP_DEFLATED) as zipped:
        zipped.writestr("captured.json", json.dumps({wrapper: filed}).encode())
    envelope = task(tmp_path, store, [body.getvalue()], rules)
    manifest = store.json(envelope["input"])
    ref = manifest["artifacts"][0]
    context = store.put(tmp_path.as_uri(), {"version": 1, "input": ref, "values": {"publication_count": len(filed)}})
    envelope["input"] = store.put(tmp_path.as_uri(), {**manifest, "version": 2,
                                                      "artifacts": [{"input": ref, "context": context}]})
    receipt = source_read.execute(envelope, store)
    assert source_read.execute(envelope, store) == receipt
    artifact = store.json(receipt)["artifacts"][0]
    assert artifact["record_count"] == len(filed)
    rows = [row for part in artifact["partitions"] for row in store.json(part["receipt"])["tables"][table]]
    assert rows == [{"record": filed[n - 1], "source_index": n} for n in kept]
    assert source_read.check({**envelope, "candidate": receipt}, store) == ({"source.output": True}, [])
