"""Exact retained keys from shipped recipes, without custom callbacks."""
import json

import pytest

from functools import partial

from bezalel.mdm.names import legal_form_key

sec_name_key = partial(legal_form_key, remove_tag=True)
from bezalel.rules.source_engine import SourceEngine
from bezalel.rules import files

@pytest.fixture(autouse=True)
def no_custom_steps(monkeypatch):
    monkeypatch.setattr('bezalel.rules.source_engine.STEPS', {})


SAMPLES = [None, '', False, 123, ['THE Inc'], {'name': 'A&B'},
           'Électricité Holdings Corporation /DE/', 'THE A&B L.L.C.',
           'Wayvane Inc.', 'WAYVANE LLC', 'KINDRED EXAMPLE PROPERTIES INC', 'KINDRED EXAMPLE PROPERTIES LP',
           'International Company Limited', 'A L L P', 'A L P', 'THE THE INC',
           'The A.G. /D E/', 'A/B INTERNATIONAL /123456/', 'A/B /1234567/',
           '\u001cThe A & B\u001f/DE/\u001e', 'Kelvin 𝑨 ﬁrm ＬＬＣ',
           'Straße Company', 'İ Company', 'ﬃ Company', 'A\u034f B',
           'A  Holdings Holdings', 'A INC /DE/\n', 'A INC /DE/\u0085',
           'A NV /DE//', 'N.V. & S.A. & B.V. & S.E. & P.L.C.']


def contract(source):
    return files.load(files.sources_root() / source / 'name-key.yaml')


def keys(config, samples):
    reading = SourceEngine(config).read(json.dumps({'names': [{'name': s} for s in samples]}).encode())
    assert not reading.deferred
    return [row['key'] for row in reading.tables['names']]


@pytest.mark.parametrize('source,oracle', [('sec.company', sec_name_key), ('gleif', legal_form_key)])
def test_shipped_recipe_matches_retained_normalizer(source, oracle):
    assert keys(contract(source), SAMPLES) == [oracle(s) for s in SAMPLES]
