"""Configured raw business addresses, read into the Company's address."""
import json
from pathlib import Path


from bezalel.bookkeeping.clean.artifacts import Artifacts
from bezalel.mdm.names import reference_code
from bezalel.rules import files
from bezalel.workers import source_read, mdm_prepare

CONTRACT = files.load(Path(__file__).parent / 'fixtures/company-address.yaml')


def retained(payload):
    """The business address as the Company carries it: its EDGAR place code
    (or, for a foreign address, its country code) read as an ISO place; a
    region only for a state or province, since SEC writes a foreign country in
    the same field ("P7"); a blank part is none."""
    address = (payload.get('addresses') or {}).get('business')
    if not isinstance(address, dict):
        return None
    place = reference_code(address.get('stateOrCountry') or address.get('countryCode'))
    return {
        'street': address.get('street1') or None,
        'street2': address.get('street2') or None,
        'city': address.get('city') or None,
        'region': (address.get('stateOrCountry') or None) if place and '-' in place else None,
        'postal_code': address.get('zipCode') or None,
        'country': place.split('-')[0] if place else None,
    }


def configured(engine, payload):
    rows = engine.read(json.dumps(payload).encode()).tables['addresses']
    return rows[0]['business_address'] if rows else None


def test_address_worker_verifier_and_preparation_preserve_exact_nested_record(tmp_path):
    store = Artifacts()
    payload = {'addresses': {'business': {'stateOrCountry': ' de ', 'street1': '  x  ', 'zipCode': '12345'}}}
    contract = store.put(tmp_path.as_uri(), CONTRACT)
    raw = store.put_bytes((tmp_path / 'source.json').as_uri(), json.dumps(payload).encode())
    manifest = store.put(tmp_path.as_uri(), {'version': 1, 'contract': contract, 'artifacts': [raw]})
    work = {'input': manifest, 'output': (tmp_path / 'reading.json').as_uri(), 'checks': ['source.output']}
    result = source_read.execute(work, store)
    assert source_read.check({**work, 'candidate': result}, store) == ({'source.output': True}, [])
    keys = {'table': 'addresses', 'dataset': 'fixture.address', 'policy': '0' * 64, 'processing': 'p' * 64,
            'consumer': 'trial', 'batch_id': 'address', 'as_of': '2026-10-04T00:00:00Z'}
    prepare = {'input': result, 'output': (tmp_path / 'mdm/manifest.json').as_uri(), 'keys': keys, 'checks': ['mdm.prepared']}
    prepared = mdm_prepare.execute(prepare, store)
    assert mdm_prepare.check({**prepare, 'candidate': prepared}, store) == ({'mdm.prepared': True}, [])
    batch = store.json(prepared)['batches'][0]
    assert json.loads((tmp_path / 'mdm' / batch['input']['path']).read_bytes()) == {'business_address': retained(payload)}
