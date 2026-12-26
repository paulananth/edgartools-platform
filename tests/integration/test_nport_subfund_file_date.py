"""Invented N-PORT records through the real reader, adapter and link engine."""
from types import SimpleNamespace

import pytest

from bezalel.bookkeeping.clean.artifacts import Artifacts
from bezalel.mdm.adapters import UnsupportedRecord, normalize
from bezalel.mdm.relationships import project, types_of
from bezalel.rules import files
from bezalel.workers.source_readings import iter_artifacts
from tests.support import source_chain


def normalized(tmp_path, source, table, row):
    store = Artifacts()
    folder = files.sources_root() / source
    root = tmp_path / source
    root.mkdir()
    raw = store.put((root / 'input.json').as_uri(), {'tables': {table: [row]}})
    context = store.put((root / 'context.json').as_uri(), {'version': 1, 'input': raw, 'values': {}})
    if not (folder / 'record.yaml').exists():  # the combine's row is the record: its read made the dates
        records = [row]
    else:
        reading = source_chain.read(store, root / 'read', files.load(folder / 'record.yaml'),
                                    [{'input': raw, 'context': context}], 2)
        records = [r['record'] for part, _ in iter_artifacts(reading, store,
                   max_bytes=10_000_000, max_rows=100) for r in part['tables'][table]]
    assert len(records) == 1
    code = source + ('.v3' if source == 'sec.nport.registrant' else '.v1')  # the registrant's identifiers moved
    contract = files.load_source(folder / 'source.yaml')['dataset_contracts'][code]['contract']
    return normalize(records[0], source_code=code, contract=contract,
                     publication={'publication_key': 'invented-delivery', 'revision': 1,
                                  'effective_at': None, 'artifact_sha256': 'a' * 64, 'member': 'invented'})


def fund_row(filed_at='2026-05-15T00:00:00+00:00'):
    """A `fund` row as the combine gives it: the latest filing as the read made it."""
    return {'series_id': 'S000000001', 'lei': None,
            'latest': {'name': 'Invented Fund', 'cik': '0000000001', 'filed_at': filed_at,
                       'date_basis': 'observed', 'date_is_provisional': 'true', 'authoritative_start': None}}


def registrant_row():
    """A `registrant` row as the combine gives it: the first and latest filing as the read made them."""
    def filing(filed_at, **fields):
        return {'filed_at': filed_at, 'date_basis': 'observed', 'date_is_provisional': 'true', **fields}
    return {'cik': '0000000001', 'latest': filing('2026-05-20T00:00:00+00:00', name='Invented Registrant'),
            'first': filing('2026-04-10T00:00:00+00:00')}


def projected(fund, company, *, resolved=True, target_profile=True):
    bindings = {fund['subject']: 'fund'}
    if resolved:
        bindings[company['subject']] = 'company'
    state = SimpleNamespace(bindings=bindings, canonical={'fund': 'fund', 'company': 'company'})
    claims = {fund['subject']: {'assertion_id': fund['assertion_id'],
              'source_meta': {'effective_at': fund['effective_at']}, 'relationships': fund['relationships']}}
    entities = {'fund': {'kind': 'fund_structure', 'status': 'accepted', 'profiles': fund['profiles']},
                'company': {'kind': 'company', 'status': 'accepted',
                            'profiles': company['profiles'] if target_profile else []}}
    return project(claims, state, entities, '2026-06-30T00:00:00+00:00', types_of(files.policy()))


def test_nport_subfund_uses_filing_observation_and_flags_unknown_inception(tmp_path):
    fund = normalized(tmp_path, 'sec.nport.fund', 'fund', fund_row())
    company = normalized(tmp_path, 'sec.nport.registrant', 'registrant', registrant_row())
    assert fund['effective_at'] == '2026-05-15T00:00:00+00:00'
    # The filing observation is data, not a standing flag: every row carries it, so a flag would fail every row on every load.
    assert (fund['provenance'].get('quality') or {}).get('flags', []) == []
    assert (company['provenance'].get('quality') or {}).get('flags', []) == []
    assert company['effective_at'] == '2026-05-20T00:00:00+00:00'
    assert company['profiles'][0]['valid_from'] == '2026-04-10T00:00:00+00:00'
    links, reviews = projected(fund, company)
    assert reviews == []
    assert [(r['type'], r['source_id'], r['target_id']) for r in links] == [('IS_SUBFUND_OF', 'fund', 'company')]
    period = links[0]['periods'][0]
    assert period['valid_from'] == '2026-05-15T00:00:00+00:00'
    assert period['valid_from_basis'] == 'observed'
    # Configured source constants retain lexical scalar text.
    assert period['properties']['source_start_date_is_provisional'] == 'true'


def test_a_registrants_stated_lei_is_a_quoted_value_and_never_its_identifier(tmp_path):
    """A trust often files its sponsor's LEI, so the LEI alone joins nothing (merge.yaml merges only under one name)."""
    row = registrant_row()
    row['latest']['lei'] = 'ZZZZ00INVENTED000156'
    company = normalized(tmp_path, 'sec.nport.registrant', 'registrant', row)
    assert sorted(company['identifiers']) == ['cik']
    assert company['cross_references']['nport_reg_lei'] == 'ZZZZ00INVENTED000156'


@pytest.mark.parametrize('resolved,target_profile,reason', [
    (False, True, 'unresolved_endpoint'),
    (True, False, 'missing_endpoint_profile'),
])
def test_file_date_does_not_bypass_endpoint_qualification(tmp_path, resolved, target_profile, reason):
    fund = normalized(tmp_path, 'sec.nport.fund', 'fund', fund_row())
    company = normalized(tmp_path, 'sec.nport.registrant', 'registrant', registrant_row())
    links, reviews = projected(fund, company, resolved=resolved, target_profile=target_profile)
    assert links == []
    assert [r['reason'] for r in reviews] == [reason]


@pytest.mark.parametrize('filed,exception,message', [
    (None, UnsupportedRecord, 'missing_provisional_file_date'),
    ('', UnsupportedRecord, 'missing_provisional_file_date'),
    ('bad-date', ValueError, 'Invalid isoformat'),
])
def test_a_missing_or_invalid_filing_date_never_becomes_today(tmp_path, filed, exception, message):
    with pytest.raises(exception, match=message):
        normalized(tmp_path, 'sec.nport.fund', 'fund', fund_row(filed))


@pytest.mark.parametrize('filing', ['latest', 'first'])
@pytest.mark.parametrize('filed,exception,message', [
    (None, UnsupportedRecord, 'missing_provisional_file_date'),
    ('', UnsupportedRecord, 'missing_provisional_file_date'),
    ('bad-date', ValueError, 'Invalid isoformat|Effective time must include a timezone'),
])
def test_registrant_requires_valid_filing_and_registration_observations(tmp_path, filing, filed, exception, message):
    row = registrant_row()
    row[filing]['filed_at'] = filed
    fund = normalized(tmp_path, 'sec.nport.fund', 'fund', fund_row())
    with pytest.raises(exception, match=message):
        company = normalized(tmp_path, 'sec.nport.registrant', 'registrant', row)
        # The link engine validates the registration interval; normalization
        # validates the source's effective observation separately.
        projected(fund, company)
