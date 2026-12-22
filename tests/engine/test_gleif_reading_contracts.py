"""The Level 1 reading keeps every record as filed, with its place in the file."""
import io
import json
import zipfile

from bezalel.bookkeeping.clean.artifacts import Artifacts
from bezalel.rules import files
from bezalel.workers import source_read
from tests.engine.test_source_stream_worker import task

RECORDS = [{"LEI": {"$": lei}, "Evidence": {"$": "keep"}} for lei in ("outside", "5493001KJTIIGC8Y1R12", "outside")]


def test_level1_preserves_each_raw_record_and_its_source_position(tmp_path):
    store, rules = Artifacts(), files.load(files.sources_root() / "gleif/level1-json.yaml")
    body = io.BytesIO()
    with zipfile.ZipFile(body, "w", compression=zipfile.ZIP_DEFLATED) as zipped:
        zipped.writestr("captured.json", json.dumps({"records": RECORDS}).encode())
    envelope = task(tmp_path, store, [body.getvalue()], rules)
    manifest = store.json(envelope["input"])
    ref = manifest["artifacts"][0]
    context = store.put(tmp_path.as_uri(), {"version": 1, "input": ref, "values": {"publication_count": 3}})
    envelope["input"] = store.put(tmp_path.as_uri(), {**manifest, "version": 2, "artifacts": [{"input": ref, "context": context}]})
    receipt = source_read.execute(envelope, store)
    assert source_read.execute(envelope, store) == receipt
    artifact = store.json(receipt)["artifacts"][0]
    assert artifact["record_count"] == 3
    rows = [row for part in artifact["partitions"] for row in store.json(part["receipt"])["tables"]["level1"]]
    assert rows == [{"record": record, "source_index": n} for n, record in enumerate(RECORDS, start=1)]
    assert source_read.check({**envelope, "candidate": receipt}, store) == ({"source.output": True}, [])
