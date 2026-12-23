"""Indexed scopes are authenticated worker inputs, never scalar-context payloads."""

import pytest

from bezalel.bookkeeping.clean.artifacts import Artifacts
from bezalel.workers import source_read
from tests.support.stream_task import contract, task


@pytest.fixture(autouse=True)
def no_custom_steps(monkeypatch):
    monkeypatch.setattr('bezalel.rules.source_engine.STEPS', {})


def lookup_task(tmp_path, store, *, streamed=True, values=None, parquet=False):
    rules = contract()
    rules['read']['lookup_sets'] = {'wanted': {'max_values':3, 'max_bytes':8, 'max_value_bytes':4}}
    rules['read']['tables']['rows']['select'] = {'member':{'lookup':'wanted','key':{'value':{'path':'n'}}}}
    if not streamed:
        del rules['read']['stream']
        rules['read']['tables']['rows']['each'] = 'records'
    data = b'{"records":[{"n":"A"},{"n":"B"},{"n":"A"}]}'
    if parquet:
        from io import BytesIO
        import pyarrow as pa
        import pyarrow.parquet as pq
        assert not streamed
        rules['read']['format'] = 'parquet'
        rules['read']['tables']['rows']['each'] = 'rows'
        buffer = BytesIO()
        pq.write_table(pa.table({'n':['A','B','A']}), buffer)
        data = buffer.getvalue()
    envelope = task(tmp_path, store, [data], rules)
    manifest = store.json(envelope['input'])
    ref = manifest['artifacts'][0]
    context = store.put(tmp_path.as_uri(), {'version':1, 'input':ref,
        'values':{} if streamed else {'source_index':1}})
    lookup = store.put(tmp_path.as_uri(), {'version':1, 'input':ref,
        'sets':{'wanted':['A']} if values is None else values})
    manifest.update(version=3, artifacts=[{'input':ref,'context':context,'lookups':lookup}])
    envelope['input'] = store.put(tmp_path.as_uri(), manifest)
    return envelope, manifest


@pytest.mark.parametrize('streamed', [False, True])
def test_combined_scope_keeps_distinct_lookup_receipts_in_mdm_publication_identity(tmp_path, streamed):
    from bezalel.workers import source_combine, mdm_prepare
    from tests.engine.test_source_combine import envelope as combine_envelope, plan, table
    store = Artifacts()
    read_task, manifest = lookup_task(tmp_path, store, streamed=streamed)
    scopes, publications = [], []
    for trial, values in enumerate([['A'], ['A','X']]):
        entry = manifest['artifacts'][0]
        body = store.json(entry['lookups']); body['sets']['wanted'] = values
        entry['lookups'] = store.put(tmp_path.as_uri(), body)
        read_task.update(input=store.put(tmp_path.as_uri(), manifest),
                         output=(tmp_path/f'reading-{trial}.json').as_uri())
        reading = source_read.execute(read_task, store)
        combined_task = combine_envelope(store, tmp_path, plan({}, {'rows':table('main','rows',{})}), {'main':reading})
        combined_task['output'] = (tmp_path/f'combined-{trial}.json').as_uri()
        combined = source_combine.execute(combined_task, store)
        assert source_combine.check({**combined_task, 'candidate':combined}, store) == ({'source.combined':True}, [])
        combined_body = store.json(combined)
        assert [r['n'] for r in combined_body['artifacts'][0]['tables']['rows']] == ['A','A']
        scope = combined_body['artifacts'][0]['input']
        assert store.json(scope)['readings'] == {'main':reading}
        scopes.append(scope['sha256'])
        prep = {'input':combined, 'output':(tmp_path/f'mdm-{trial}/manifest.json').as_uri(),
                'checks':['mdm.prepared'], 'keys':{'table':'rows','dataset':'fixture',
                  'policy':'0'*64,'processing':'p'*64,'consumer':'trial','batch_id':'lookup','as_of':'2026-10-08T00:00:00Z'}}
        prepared = mdm_prepare.execute(prep, store)
        assert mdm_prepare.check({**prep,'candidate':prepared}, store) == ({'mdm.prepared':True}, [])
        publications.append(store.json(prepared)['batches'][0]['input']['publication']['publication_key'])
    assert len(set(scopes)) == len(set(publications)) == 2


def _pair_task(tmp_path, store, ids, *, value_column="isin"):
    """Ticket 91: a streamed TSV of holdings takes each holding's ISIN from a pair set
    derived from another verified reading (the holdings' identifier rows)."""
    from bezalel.control_contract import canonical
    from tests.support.stream_task import delimited_contract, zipped
    rules = delimited_contract(member="A.tsv")
    rules["read"]["tables"]["rows"]["columns"] = {
        "n": {"text": {"path": "n"}},
        "isin": {"member_value": {"lookup": "isin", "key": {"text": {"path": "n"}}, "on_many": "null"}}}
    rules["read"]["lookup_sets"] = {"isin": {"max_values": 10, "max_bytes": 256, "max_value_bytes": 12, "pairs": True}}
    envelope = task(tmp_path, store, [zipped({"A.tsv": "n\tname\n1\tx\n2\ty\n3\tz\n"})], rules)
    manifest = store.json(envelope["input"])
    ref = manifest["artifacts"][0]
    chunk = {"version": 1, "tables": {"ids": ids}, "deferred": []}
    part = {"receipt": store.put(tmp_path.as_uri(), chunk), "bytes": len(canonical(chunk).encode()),
            "first_ordinal": 1, "record_count": len(ids)}
    reading = store.put(tmp_path.as_uri(), {"version": 2, "contract": envelope["input"], "artifacts": [{
        "input": store.put(tmp_path.as_uri(), {"captured": "identifiers"}), "record_count": len(ids),
        "expanded_bytes": 100, "table_names": ["ids"], "partitions": [part]}]})
    spec = {"readings": [reading], "table": "ids", "column": "holding", "max_input_bytes": 1024**2, "max_input_rows": 100}
    if value_column:
        spec["value_column"] = value_column
    context = store.put(tmp_path.as_uri(), {"version": 1, "input": ref, "values": {}})
    lookups = store.put(tmp_path.as_uri(), {"version": 2, "input": ref, "sets": {"isin": spec}})
    manifest.update(version=3, artifacts=[{"input": ref, "context": context, "lookups": lookups}])
    envelope["input"] = store.put(tmp_path.as_uri(), manifest)
    return envelope
