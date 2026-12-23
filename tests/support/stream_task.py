"""A streaming source.read task over invented files."""
import json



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
