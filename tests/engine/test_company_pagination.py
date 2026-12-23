"""Raw continuation pages read with generic rules, as the old pagination loader read them."""
import json

import pytest

from bezalel.bookkeeping.clean.artifacts import Artifacts
from bezalel.rules import files
from bezalel.rules.source_engine import SourceEngine
from bezalel.workers import source_read, source_combine, mdm_prepare
from tests.support.exact import require_tables
from tests.engine.test_company_preparation import filing_row
from tests.engine.test_source_combine import envelope, group, join, plan, table

CONTRACT = files.load(files.sources_root() / 'sec.company' / 'pagination.yaml')
CONTEXT = {'cik': 1, 'sync_run_id': 'capture', 'raw_object_id': '0' * 64, 'load_mode': 'default'}


def configured(page):
    return SourceEngine(CONTRACT).read(json.dumps(page).encode(), context=CONTEXT).tables['filings']


def row(accession, **filed):
    return filing_row(accession, CONTEXT, **filed)


def read(store, root, name, body, payload, context):
    raw = store.put_bytes((root / f'{name}.json').as_uri(), json.dumps(payload).encode())
    bound = store.put(root.as_uri(), {'version': 1, 'input': raw, 'values': context})
    contract = store.put(root.as_uri(), body)
    manifest = store.put(root.as_uri(), {'version': 2, 'contract': contract, 'artifacts': [{'input': raw, 'context': bound}]})
    work = {'input': manifest, 'output': (root / f'{name}-reading.json').as_uri(), 'checks': ['source.output']}
    result = source_read.execute(work, store)
    assert source_read.check({**work, 'candidate': result}, store) == ({'source.output': True}, [])
    return result


def test_recent_and_raw_pages_combine_prepare_and_keep_capture_scope(tmp_path):
    store = Artifacts()
    main_body = files.source('sec.company')
    main = read(store, tmp_path, 'main', main_body, {'name': 'Company', 'filings': {'recent': {
        'accessionNumber': ['recent'], 'form': ['10-K']}}},
        {**CONTEXT, 'recent_limit': None, 'last_synced_at': '2026-10-04T00:00:00Z'})
    page = read(store, tmp_path, 'page', CONTRACT, {'accessionNumber': ['old', 'older'], 'form': ['20-F', '10-K']}, CONTEXT)
    combination = plan({'forms': group(['main', 'page'], 'filings', 'cik', 'form', distinct=True,
        order_by=('form',), dq_checks={'sync_run_id': 'capture'})},
        {'company': table('main', 'company', {'forms': join('forms')}, dq_checks={'last_sync_run_id': 'capture'})})
    work = envelope(store, tmp_path, combination, {'main': main, 'page': page})
    result = source_combine.execute(work, store)
    assert source_combine.check({**work, 'candidate': result}, store) == ({'source.combined': True}, [])
    rows = store.json(result)['artifacts'][0]['tables']['company']
    assert rows[0]['forms'] == ['10-K', '20-F']
    scope = store.json(store.json(result)['artifacts'][0]['input'])
    assert scope['readings'] == {'main': main, 'page': page}
    prepare = {'input': result, 'output': (tmp_path / 'mdm/manifest.json').as_uri(), 'checks': ['mdm.prepared'],
        'keys': {'table': 'company', 'dataset': 'sec.company.v1', 'policy': '0' * 64, 'processing': 'p' * 64,
                 'consumer': 'trial', 'batch_id': 'page', 'as_of': '2026-10-04T00:00:00Z'}}
    prepared = mdm_prepare.execute(prepare, store)
    assert mdm_prepare.check({**prepare, 'candidate': prepared}, store) == ({'mdm.prepared': True}, [])
    batch = store.json(prepared)['batches'][0]
    require_tables(json.loads((tmp_path / 'mdm' / batch['input']['path']).read_bytes()), rows[0])
    # A foreign capture cannot enter the form evidence, even with the same CIK.
    foreign = read(store, tmp_path, 'foreign', CONTRACT, {'accessionNumber': ['old'], 'form': ['20-F']},
                   {**CONTEXT, 'sync_run_id': 'foreign'})
    bad = envelope(store, tmp_path, combination, {'main': main, 'page': foreign})
    bad['output'] = (tmp_path / 'bad.json').as_uri()
    with pytest.raises(ValueError, match='row check failed'):
        source_combine.execute(bad, store)
    assert not (tmp_path / 'bad.json').exists()
