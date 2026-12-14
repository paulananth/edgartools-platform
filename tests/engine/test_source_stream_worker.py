"""Actual configured streaming, immutable parts and independent verification."""
import io
import json
import struct
import zipfile

import pytest

from bezalel.bookkeeping.clean.artifacts import Artifacts
from bezalel.bookkeeping.clean.config import Blocked
from bezalel.rules.source_engine import SourceEngine, SourceRejected
from bezalel.workers import source_read


def contract():
    return {"execution": {"profile": "source.read", "workers": 1, "max_artifacts": 2},
            "read": {"format": "json", "limits": {"max_bytes": 4096, "max_records": 100},
                     "context": {"source_index": {"type": "integer"}},
                     "tables": {"rows": {"each": ".", "columns": {
                         "n": {"value": {"path": "n"}},
                         "index": {"context": {"name": "source_index"}}}}},
                     "stream": {"wrapper": "records", "container": "none", "max_input_bytes": 65536,
                         "max_bytes": 65536, "max_record": 4096, "max_records": 100,
                         "max_depth": 64, "min_integer": -(2**63), "record_encoding": "python",
                         "ordinal_context": "source_index", "partition_bytes": 4096,
                         "partition_records": 2, "max_partitions": 10,
                         "max_spool_bytes": 65536, "max_output_rows": 100}}}


def task(tmp_path, store, bodies, rules=None):
    rules = rules or contract()
    pinned = store.put_bytes((tmp_path / "contract.yaml").as_uri(), json.dumps(rules).encode())
    refs = [store.put_bytes((tmp_path / f"source-{i}").as_uri(), body) for i, body in enumerate(bodies)]
    manifest = store.put(tmp_path.as_uri(), {"version": 1, "contract": pinned, "artifacts": refs})
    return {"input": manifest, "output": (tmp_path / "reading.json").as_uri(), "checks": ["source.output"]}


def test_configured_projection_partitions_retries_and_independent_verification(tmp_path):
    store = Artifacts()
    body = json.dumps({"records": [{"n": i} for i in range(5)]}).encode()
    envelope = task(tmp_path, store, [body])
    receipt = source_read.execute(envelope, store)
    assert source_read.execute(envelope, store) == receipt
    found = store.json(receipt)
    reading = found["artifacts"][0]
    assert found["version"] == 2 and reading["record_count"] == 5
    assert reading["expanded_bytes"] == len(body)
    assert [(p["first_ordinal"], p["record_count"]) for p in reading["partitions"]] == [(1, 2), (3, 2), (5, 1)]
    rows = [row for part in reading["partitions"] for row in store.json(part["receipt"])["tables"]["rows"]]
    assert rows == [{"n": i, "index": i + 1} for i in range(5)]
    checks, proofs = source_read.check({**envelope, "candidate": receipt}, store)
    assert checks == {"source.output": True} and proofs == []


@pytest.mark.parametrize("bad", [b'{"records":[{"n":1}]} null', b'{"records":[{"n":1},{"n":2,"n":3}]}'])
def test_no_partitions_or_index_publish_before_all_inputs_reach_eof(tmp_path, bad):
    store = Artifacts()
    good = b'{"records":[{"n":1},{"n":2},{"n":3}]}'
    envelope = task(tmp_path, store, [good, bad])
    with pytest.raises(SourceRejected):
        source_read.execute(envelope, store)
    assert not (tmp_path / "reading.json").exists()
    assert not (tmp_path / "reading.json.parts").exists()


def test_zip_stream_projects_one_authenticated_member(tmp_path):
    store = Artifacts()
    buffer = io.BytesIO()
    body = b'{"records":[{"n":9007199254740993}]}'
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("captured.json", body)
    rules = contract()
    rules["read"]["stream"]["container"] = "zip"
    envelope = task(tmp_path, store, [buffer.getvalue()], rules)
    receipt = source_read.execute(envelope, store)
    reading = store.json(receipt)["artifacts"][0]
    assert reading["expanded_bytes"] == len(body)
    assert store.json(reading["partitions"][0]["receipt"])["tables"]["rows"] == [{"n": 9007199254740993, "index": 1}]


@pytest.mark.parametrize("declared", [
    {},  # a reading states no file size
    {"max_input_bytes": 1, "max_bytes": 1, "max_spool_bytes": 1, "max_partitions": 1}])  # and one it states refuses nothing
@pytest.mark.parametrize("container", ["none", "zip"])
def test_a_file_is_never_refused_for_its_size(tmp_path, declared, container):
    store = Artifacts()
    rules = contract()
    for key in ("max_input_bytes", "max_bytes", "max_spool_bytes", "max_partitions"):
        del rules["read"]["stream"][key]
    rules["read"]["stream"].update(declared, container=container)
    body = b'{"records":[{"n":1},{"n":2},{"n":3}]}'
    if container == "zip":
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("captured.json", body)
        body = buffer.getvalue()
    receipt = source_read.execute(task(tmp_path, store, [body], rules), store)
    assert store.json(receipt)["artifacts"][0]["record_count"] == 3


@pytest.mark.parametrize("changes", [{"partition_bytes": 1}, {"max_output_rows": 1}])
def test_projection_bounds_fail_without_publishing(tmp_path, changes):
    store = Artifacts()
    rules = contract()
    rules["read"]["stream"].update(changes)
    envelope = task(tmp_path, store, [b'{"records":[{"n":1},{"n":2},{"n":3}]}'], rules)
    with pytest.raises((SourceRejected, ValueError)):
        source_read.execute(envelope, store)
    assert not (tmp_path / "reading.json.parts").exists()


def test_unknown_stream_fields_are_refused_before_opening_the_source(tmp_path):
    rules = contract()
    rules["read"]["stream"]["surprise"] = True
    store = Artifacts()
    envelope = task(tmp_path, store, [b'{"records":[]}'], rules)
    with pytest.raises(ValueError, match="every framing"):
        source_read.execute(envelope, store)


def test_a_bare_array_streams_each_element_with_its_position(tmp_path):
    """Ticket 104: with no wrapper, each element of a bare array is a record; a
    nested list's rows keep their element's position (`ordinal_context`)."""
    rules = contract()
    rules["read"]["stream"]["wrapper"] = None
    rules["read"]["tables"]["rows"] = {"each": "data", "columns": {
        "figi": {"text": {"path": "figi"}}, "index": {"context": {"name": "source_index"}}}}
    store = Artifacts()
    body = b'[{"data":[{"figi":"F1"},{"figi":"F2"}]},{"warning":"none"},{"data":[{"figi":"F3"}]}]'
    envelope = task(tmp_path, store, [body], rules)
    receipt = source_read.execute(envelope, store)
    reading = store.json(receipt)["artifacts"][0]
    assert reading["record_count"] == 3
    rows = [row for part in reading["partitions"] for row in store.json(part["receipt"])["tables"]["rows"]]
    assert rows == [{"figi": "F1", "index": 1}, {"figi": "F2", "index": 1}, {"figi": "F3", "index": 3}]
    assert source_read.check({**envelope, "candidate": receipt}, store) == ({"source.output": True}, [])
    wrapped = task(tmp_path / "wrapped", store, [b'{"records":[{"data":[]}]}'], rules)
    with pytest.raises(SourceRejected):
        source_read.execute(wrapped, store)


@pytest.mark.parametrize("values", [{}, {"required": 7}, {"required": "ok", "surprise": True}])
def test_empty_array_still_validates_bound_context(tmp_path, values):
    store = Artifacts()
    rules = contract()
    rules["read"]["context"]["required"] = {"type": "text"}
    envelope = task(tmp_path, store, [b'{"records":[]}'], rules)
    manifest = store.json(envelope["input"])
    ref = manifest["artifacts"][0]
    context = store.put(tmp_path.as_uri(), {"version": 1, "input": ref, "values": values})
    manifest.update(version=2, artifacts=[{"input": ref, "context": context}])
    envelope["input"] = store.put(tmp_path.as_uri(), manifest)
    with pytest.raises(SourceRejected, match="invalid_context"):
        source_read.execute(envelope, store)
    assert not (tmp_path / "reading.json").exists()


def test_index_byte_budget_is_checked_before_partition_publication(tmp_path, monkeypatch):
    store = Artifacts()
    envelope = task(tmp_path, store, [b'{"records":[{"n":1}]}'])
    monkeypatch.setattr(source_read, "OUTPUT_BYTES", 1)
    with pytest.raises(ValueError, match="index exceeds"):
        source_read.execute(envelope, store)
    assert not (tmp_path / "reading.json.parts").exists()


def test_stream_contract_cannot_silently_use_the_eager_facade():
    with pytest.raises(SourceRejected, match="worker framing boundary"):
        SourceEngine(contract())


def test_partition_byte_accounting_handles_nested_unicode_and_escaped_values(tmp_path):
    store = Artifacts()
    values = [{"text": "é🦀\n\"", "array": [1, True, None]}, "\\", 9007199254740993]
    rules = contract()
    rules["read"]["stream"]["partition_records"] = 100
    first = {"version": 1, "tables": {"rows": [{"n": values[0], "index": 1}]}, "deferred": []}
    rules["read"]["stream"]["partition_bytes"] = len(json.dumps(first, ensure_ascii=False,
        separators=(",", ":"), sort_keys=True).encode())
    body = json.dumps({"records": [{"n": value} for value in values]}, ensure_ascii=False).encode()
    envelope = task(tmp_path, store, [body], rules)
    receipt = source_read.execute(envelope, store)
    parts = store.json(receipt)["artifacts"][0]["partitions"]
    assert parts[0]["record_count"] == 1
    assert parts[0]["bytes"] == rules["read"]["stream"]["partition_bytes"]
    assert source_read.check({**envelope, "candidate": receipt}, store) == ({"source.output": True}, [])


def test_forged_zip_expanded_length_is_refused_before_partition_publication(tmp_path):
    body = b'{"records":[{"n":1}]}'
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("captured.json", body)
    data = bytearray(buffer.getvalue())
    central = data.index(b"PK\x01\x02")
    struct.pack_into("<I", data, central + 24, len(body) + 1)
    # Python's ZIP reader accepts this forged size with valid content/CRC.
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert archive.read(archive.infolist()[0]) == body
    rules = contract()
    rules["read"]["stream"]["container"] = "zip"
    store = Artifacts()
    envelope = task(tmp_path, store, [bytes(data)], rules)
    with pytest.raises(ValueError, match="expanded length"):
        source_read.execute(envelope, store)
    assert not (tmp_path / "reading.json.parts").exists()


def test_zip_crc_corruption_is_refused_before_partition_publication(tmp_path):
    body = b'{"records":[{"n":1}]}'
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr("captured.json", body)
    data = buffer.getvalue().replace(body, b'{"records":[{"n":2}]}', 1)
    rules = contract()
    rules["read"]["stream"]["container"] = "zip"
    store = Artifacts()
    envelope = task(tmp_path, store, [data], rules)
    with pytest.raises(SourceRejected):
        source_read.execute(envelope, store)
    assert not (tmp_path / "reading.json.parts").exists()


@pytest.mark.parametrize("entrypoint", ["facade", "worker"])
@pytest.mark.parametrize("with_input_bound", [False, True])
def test_malformed_read_keeps_the_native_contract_refusal(tmp_path, entrypoint, with_input_bound):
    rules = contract()
    rules["read"] = None
    if with_input_bound:
        rules["execution"]["max_input_bytes"] = 32 * 1024**2
    with pytest.raises(SourceRejected, match="contract"):
        if entrypoint == "facade":
            SourceEngine(rules)
        else:
            store = Artifacts()
            envelope = task(tmp_path, store, [b'{"records":[]}'], rules)
            source_read.execute(envelope, store)


@pytest.mark.parametrize("expected", [0, 1, 3, -1, 101, True])
def test_stream_publication_count_refuses_mismatch_before_output(tmp_path, expected):
    store = Artifacts()
    rules = contract()
    rules["read"]["context"]["publication_count"] = {"type": "integer"}
    rules["read"]["stream"]["expected_records_context"] = "publication_count"
    envelope = task(tmp_path, store, [b'{"records":[{"n":1},{"n":2}]}'], rules)
    manifest = store.json(envelope["input"])
    ref = manifest["artifacts"][0]
    context = store.put(tmp_path.as_uri(), {"version":1,"input":ref,"values":{"publication_count":expected}})
    envelope["input"] = store.put(tmp_path.as_uri(), {**manifest,"version":2,"artifacts":[{"input":ref,"context":context}]})
    with pytest.raises((ValueError, SourceRejected)):
        source_read.execute(envelope, store)
    assert not (tmp_path / "reading.json").exists()
    assert not (tmp_path / "reading.json.parts").exists()


def test_stream_publication_count_is_bound_to_input_and_checked_through_eof(tmp_path):
    store = Artifacts()
    rules = contract()
    rules["read"]["context"]["publication_count"] = {"type":"integer"}
    rules["read"]["stream"]["expected_records_context"] = "publication_count"
    envelope = task(tmp_path, store, [b'{"records":[{"n":1},{"n":2}]}'], rules)
    manifest = store.json(envelope["input"])
    ref = manifest["artifacts"][0]
    context = store.put(tmp_path.as_uri(), {"version":1,"input":ref,"values":{"publication_count":2}})
    envelope["input"] = store.put(tmp_path.as_uri(), {**manifest,"version":2,"artifacts":[{"input":ref,"context":context}]})
    receipt = source_read.execute(envelope, store)
    assert store.json(receipt)["artifacts"][0]["record_count"] == 2
    assert store.json(receipt)["artifacts"][0]["context"] == context
    assert source_read.check({**envelope,"candidate":receipt}, store) == ({"source.output":True},[])


def test_a_derived_count_is_the_one_producer_row_whose_row_match_holds(tmp_path):
    from tests.engine.test_source_combine import reading
    store = Artifacts()
    rules = contract()
    rules["read"]["context"]["publication_count"] = {"type":"integer"}
    rules["read"]["stream"]["expected_records_context"] = "publication_count"
    envelope = task(tmp_path, store, [b'{"records":[{"n":1},{"n":2}]}'], rules)
    manifest = store.json(envelope["input"])
    ref = manifest["artifacts"][0]
    producer = reading(store, tmp_path, {"meta": [{"uri": ref["uri"], "hash": ref["sha256"], "count": 2}]})

    def run(key):
        bound = {"version": 2, "input": ref, "reading": producer, "table": "meta", "columns": {"publication_count": "count"},
                 key: {"uri": {"input": "uri"}, "hash": {"input": "sha256"}}, "max_bytes": 1 << 20, "max_rows": 100}
        context = store.put(tmp_path.as_uri(), bound)
        envelope["input"] = store.put(tmp_path.as_uri(), {**manifest, "version": 2, "artifacts": [{"input": ref, "context": context}]})
        return source_read.execute(envelope, store)

    assert store.json(run("row_match"))["artifacts"][0]["record_count"] == 2
    with pytest.raises(ValueError, match="exact reading, table, columns, row_match and limits"):
        run("checks")


def delimited_contract(member=None, encoding="utf-8"):
    """Ticket 89: one TSV of a ZIP of tables, read one record at a time."""
    rules = contract()
    rules["read"]["tables"]["rows"]["columns"] = {"n": {"integer": {"path": "n"}}, "name": {"text": {"path": "name"}},
                                                  "index": {"context": {"name": "source_index"}}}
    stream = rules["read"]["stream"]
    for key in ("wrapper", "min_integer", "record_encoding"):
        del stream[key]
    stream.update(framing="delimited", delimited={"format": "tsv", "encoding": encoding}, container="zip",
                  **({"member": member} if member else {}))
    return rules


def zipped(members):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, body in members.items():
            archive.writestr(name, body)
    return out.getvalue()


def test_a_tsv_of_a_zip_of_tables_streams_into_pieces_and_verifies(tmp_path):
    store = Artifacts()
    table = "n\tname\n" + "".join(f"{i}\tissuer {i} \"A\"\n" for i in range(5))
    body = zipped({"OTHER.tsv": "x\n1\n", "HOLDING.tsv": table, "README.txt": "about"})
    envelope = task(tmp_path, store, [body], delimited_contract(member="HOLDING*.tsv"))
    receipt = source_read.execute(envelope, store)
    reading = store.json(receipt)["artifacts"][0]
    assert reading["record_count"] == 5 and reading["expanded_bytes"] == len(table.encode())
    assert [(p["first_ordinal"], p["record_count"]) for p in reading["partitions"]] == [(1, 2), (3, 2), (5, 1)]
    rows = [row for part in reading["partitions"] for row in store.json(part["receipt"])["tables"]["rows"]]
    assert rows == [{"n": i, "name": f'issuer {i} "A"', "index": i + 1} for i in range(5)]
    assert source_read.check({**envelope, "candidate": receipt}, store) == ({"source.output": True}, [])


@pytest.mark.parametrize("change, message", [
    ({"member": "NOTHING*.tsv"}, "member pattern"),
    ({"member": "*.tsv"}, "member pattern"),  # two tables match: never a guess
])
def test_a_member_pattern_must_name_exactly_one_table(tmp_path, change, message):
    store = Artifacts()
    body = zipped({"A.tsv": "n\tname\n1\tx\n", "B.tsv": "n\tname\n2\ty\n"})
    with pytest.raises(Exception, match=message):
        source_read.execute(task(tmp_path, store, [body], delimited_contract(**change)), store)
    assert not list(tmp_path.glob("reading.json*"))


@pytest.mark.parametrize("delimited", [{"format": "psv", "encoding": "utf-8"},
                                       {"format": "tsv", "encoding": ["utf-8", "windows-1252"]},
                                       {"format": "tsv"}])
def test_a_delimited_stream_declares_its_format_and_one_encoding(tmp_path, delimited):
    rules = delimited_contract(member="A.tsv")
    rules["read"]["stream"]["delimited"] = delimited
    with pytest.raises(Exception, match="format"):
        source_read.execute(task(tmp_path, Artifacts(), [zipped({"A.tsv": "n\n1\n"})], rules), Artifacts())


def test_a_ragged_row_refuses_the_whole_stream_before_any_piece_is_published(tmp_path):
    store = Artifacts()
    body = zipped({"A.tsv": "n\tname\n1\tx\n2\ty\textra\n"})
    with pytest.raises(SourceRejected, match="malformed"):
        source_read.execute(task(tmp_path, store, [body], delimited_contract(member="A.tsv")), store)
    assert not list(tmp_path.glob("reading.json*"))


def test_each_piece_locates_its_tables_and_a_reader_decodes_only_those_it_uses(tmp_path):
    from bezalel.workers import source_readings
    store = Artifacts()
    rules = contract()
    rules["read"]["tables"]["texts"] = {"each": ".", "columns": {"text": {"value": {"path": "text"}}}}
    body = json.dumps({"records": [{"n": i, "text": f"é🦀\"{i}"} for i in range(5)]}, ensure_ascii=False).encode()
    receipt = source_read.execute(task(tmp_path, store, [body], rules), store)
    reading = store.json(receipt)["artifacts"][0]
    for part in reading["partitions"]:
        data = store.verified(part["receipt"])
        piece = json.loads(data)
        assert {name: json.loads(data[start:end]) for name, (start, end, _) in part["tables"].items()} \
            == piece["tables"]
        assert {name: count for name, (_, _, count) in part["tables"].items()} \
            == {name: len(rows) for name, rows in piece["tables"].items()}

    def read(tables, max_rows=100):
        return [row for _, _, chunk, _ in source_readings.iter_load(
                    receipt, store, max_bytes=10**6, max_rows=max_rows, tables=tables)
                for rows in chunk["tables"].values() for row in rows]
    assert read(["rows"]) == [{"n": i, "index": i + 1} for i in range(5)]
    assert read(None) == [row for part in reading["partitions"]
                          for rows in store.json(part["receipt"])["tables"].values() for row in rows]
    # The rows a reader leaves undecoded still count against its budget.
    with pytest.raises(ValueError, match="row budget"):
        read(["rows"], max_rows=9)
