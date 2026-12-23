"""Company main reading composition: the Company, its filings and its address, as the old loaders read them."""
import json


from bezalel.bookkeeping.clean.artifacts import Artifacts
from bezalel.rules import files
from bezalel.workers import source_read, source_combine, mdm_prepare
from tests.engine.test_company_address import retained as retained_address
from tests.engine.test_source_combine import envelope, group, join, plan, table
from tests.support import sec_rows


CONTRACT = files.source('sec.company')
CONTEXT = {'cik': 1, 'sync_run_id': 'capture', 'raw_object_id': '0' * 64,
           'load_mode': 'default', 'recent_limit': None, 'last_synced_at': '2026-10-04T00:00:00Z'}


def company_row(context=CONTEXT, **filed):
    return sec_rows.company_row(context, **filed)


def filing_row(accession, context=CONTEXT, **filed):
    return sec_rows.filing_row(accession, context, **filed)


def test_receipt_bound_main_read_combine_prepare_and_repeat(tmp_path):
    store = Artifacts()
    payload = {'name': 'Example', 'addresses': {'business': {'stateOrCountry': 'DE'}},
               'filings': {'recent': {'accessionNumber': ['a', 'b', 'c'], 'form': ['8-K', '10-K', '8-K']}}}
    raw = store.put_bytes((tmp_path / 'source.json').as_uri(), json.dumps(payload).encode())
    context = {**CONTEXT, 'raw_object_id': raw['sha256']}
    bound = store.put(tmp_path.as_uri(), {'version': 1, 'input': raw, 'values': context})
    contract = store.put(tmp_path.as_uri(), CONTRACT)
    manifest = store.put(tmp_path.as_uri(), {'version': 2, 'contract': contract, 'artifacts': [{'input': raw, 'context': bound}]})
    work = {'input': manifest, 'output': (tmp_path / 'reading.json').as_uri(), 'checks': ['source.output']}
    result = source_read.execute(work, store)
    assert source_read.check({**work, 'candidate': result}, store) == ({'source.output': True}, [])
    combination = plan({
        'forms': group('main', 'filings', 'cik', 'form', distinct=True, order_by=('form',), dq_checks={'sync_run_id': 'capture'}),
        'address': group('main', 'addresses', 'cik', 'business_address', mode='last', dq_checks={'last_sync_run_id': 'capture'}),
    }, {'company': table('main', 'company', {'forms': join('forms'), 'business_address': join('address')}, dq_checks={'last_sync_run_id': 'capture'})})
    combined_work = envelope(store, tmp_path, combination, {'main': result})
    combined = source_combine.execute(combined_work, store)
    assert source_combine.check({**combined_work, 'candidate': combined}, store) == ({'source.combined': True}, [])
    assert source_combine.execute(combined_work, store) == combined
    company = company_row(context, entity_name='Example', forms=['10-K', '8-K'],
                          business_address=retained_address(payload))
    assert store.json(combined)['artifacts'][0]['tables']['company'] == [company]
    keys = {'table': 'company', 'dataset': 'sec.company.v1', 'policy': '0' * 64, 'processing': 'p' * 64,
            'consumer': 'trial', 'batch_id': 'main', 'as_of': CONTEXT['last_synced_at']}
    prepare = {'input': combined, 'output': (tmp_path / 'mdm/manifest.json').as_uri(), 'keys': keys, 'checks': ['mdm.prepared']}
    prepared = mdm_prepare.execute(prepare, store)
    assert mdm_prepare.check({**prepare, 'candidate': prepared}, store) == ({'mdm.prepared': True}, [])
    batch = store.json(prepared)['batches'][0]
    assert json.loads((tmp_path / 'mdm' / batch['input']['path']).read_bytes()) == company
