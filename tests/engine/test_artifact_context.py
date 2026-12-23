"""Caller facts and bounds are explicit, pinned, and independently reread."""
from __future__ import annotations

import copy
import json
from pathlib import Path


from bezalel.bookkeeping.clean.artifacts import Artifacts
from bezalel.workers import mdm_prepare, source_read
from tests.support.sec_rows import filing_row

CONTRACT = Path(__file__).parent / 'fixtures/filing-complete.yaml'
PAYLOAD = {'cik': 7, 'filings': {'recent': {
    'accessionNumber': ['one', 'two'], 'form': ['10-K', '8-K'],
    'filingDate': ['2024-02-29', 'bad'], 'reportDate': ['2023-12-31'],
    'size': [9007199254740993, 'invalid'], 'isXBRL': [0.9, True],
    'isInlineXBRL': ['０', ' +１ '], 'primaryDocument': [' a.htm ', 'b.htm']}}}
VALUES = {'cik': 320193, 'sync_run_id': 'capture', 'raw_object_id': 'raw-id', 'load_mode': 'default', 'recent_limit': None}


# The 18 columns of each filing, as the old filing loader wrote them: the
# caller's CIK and run facts (not the document's), dates on the calendar, a
# size that is not an integer dropped, and a flag that is not one false.
ONE = filing_row('one', VALUES, form='10-K', filing_date='2024-02-29', report_date='2023-12-31',
                 size=9007199254740993, primary_document=' a.htm ')
TWO = filing_row('two', VALUES, form='8-K', is_xbrl=True, is_inline_xbrl=True,
                 primary_document='b.htm')


def task(tmp_path, values=VALUES):
    store = Artifacts()
    contract = store.put_bytes((tmp_path / 'contract.yaml').as_uri(), CONTRACT.read_bytes())
    raw = store.put_bytes((tmp_path / 'input.json').as_uri(), json.dumps(PAYLOAD).encode())
    bound = store.put(tmp_path.as_uri(), {'version': 1, 'input': raw, 'values': values})
    manifest = store.put(tmp_path.as_uri(), {'version': 2, 'contract': contract, 'artifacts': [{'input': raw, 'context': bound}]})
    return store, {'input': manifest, 'output': (tmp_path / 'output.json').as_uri(), 'checks': ['source.output']}


def test_context_identity_survives_prepare_and_verification(tmp_path):
    store, envelope = task(tmp_path)
    manifest = store.json(envelope['input'])
    second = copy.deepcopy(manifest['artifacts'][0])
    second['context'] = store.put(tmp_path.as_uri(), {'version': 1, 'input': second['input'], 'values': {**VALUES, 'sync_run_id': 'second'}})
    manifest['artifacts'].append(second)
    envelope['input'] = store.put(tmp_path.as_uri(), manifest)
    reading = source_read.execute(envelope, store)
    prepare = {'input': reading, 'output': (tmp_path / 'mdm/manifest.json').as_uri(), 'checks': ['mdm.prepared'], 'keys': {
        'table': 'filings', 'dataset': 'qualification.filings', 'policy': '0' * 64, 'processing': 'p' * 64, 'consumer': 'test/filings', 'batch_id': 'trial', 'as_of': '2026-10-03T00:00:00Z'}}
    receipt = mdm_prepare.execute(prepare, store)
    assert mdm_prepare.check({**prepare, 'candidate': receipt}, store) == ({'mdm.prepared': True}, [])
    batches = store.json(receipt)['batches']
    assert len(batches) == 2
    assert len({batch['input']['path'] for batch in batches}) == 2
    assert len({batch['batch_id'] for batch in batches}) == 2
    assert len({batch['input']['publication']['publication_key'] for batch in batches}) == 2


def test_an_artifact_that_selects_no_rows_prepares_no_batch(tmp_path):
    # A zero recent limit reads the document and selects none of its filings;
    # preparation then makes one batch, from the artifact that selected rows.
    store, envelope = task(tmp_path)
    manifest = store.json(envelope['input'])
    unselected = copy.deepcopy(manifest['artifacts'][0])
    unselected['context'] = store.put(tmp_path.as_uri(), {'version': 1, 'input': unselected['input'],
                                                           'values': {**VALUES, 'recent_limit': 0}})
    manifest['artifacts'].append(unselected)
    envelope['input'] = store.put(tmp_path.as_uri(), manifest)
    reading = source_read.execute(envelope, store)
    assert [len(a['tables']['filings']) for a in store.json(reading)['artifacts']] == [2, 0]
    prepare = {'input': reading, 'output': (tmp_path / 'mdm/manifest.json').as_uri(), 'checks': ['mdm.prepared'], 'keys': {
        'table': 'filings', 'dataset': 'qualification.filings', 'policy': '0' * 64, 'processing': 'p' * 64, 'consumer': 'test/filings',
        'batch_id': 'trial', 'as_of': '2026-10-03T00:00:00Z'}}
    receipt = mdm_prepare.execute(prepare, store)
    assert mdm_prepare.check({**prepare, 'candidate': receipt}, store) == ({'mdm.prepared': True}, [])
    assert [b['input']['record_count'] for b in store.json(receipt)['batches']] == [2]
