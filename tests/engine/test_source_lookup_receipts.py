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


@pytest.mark.parametrize('stated', [{}, {'max_input_bytes': 1}])
def test_a_derived_lookup_reads_a_producer_reading_of_any_size(tmp_path, stated):
    from bezalel.workers import source_readings
    store = Artifacts()
    read_task, manifest = lookup_task(tmp_path, store, values={'wanted': ['A']})
    read_task['output'] = (tmp_path / 'producer.json').as_uri()
    reading = source_read.execute(read_task, store)
    ref = manifest['artifacts'][0]['input']
    lookup = store.put(tmp_path.as_uri(), {'version': 2, 'input': ref, 'sets': {'wanted': {
        'readings': [reading], 'table': 'rows', 'column': 'n', 'max_input_rows': 10, **stated}}})
    declared = {'read': {'lookup_sets': {'wanted': {'max_values': 3, 'max_bytes': 8, 'max_value_bytes': 4}}}}
    assert source_readings.lookup_sets(ref, lookup, store, declared) == {'wanted': ['A', 'A']}
