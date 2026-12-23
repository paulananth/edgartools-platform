"""An edit to what a worker reads changes that worker's identity."""
from pathlib import Path

import pytest

from bezalel.workers import source_read, source_readings


@pytest.mark.parametrize('module_name,changed_name', [('source_read', 'source_readings'),
                                                     ('mastering_merge', 'relationships')])
def test_evidence_and_relationship_edits_change_the_owning_runtime(monkeypatch, module_name, changed_name):
    from bezalel.workers import mastering_merge
    from bezalel.mdm import relationships
    from bezalel.workers.__main__ import runtime

    module = {'source_read': source_read, 'mastering_merge': mastering_merge}[module_name]
    changed = Path({'source_readings': source_readings, 'relationships': relationships}[changed_name].__file__)
    before = runtime(module)
    read_bytes = Path.read_bytes
    monkeypatch.setattr(Path, 'read_bytes', lambda p: read_bytes(p) + (b'\n# edit\n' if p == changed else b''))
    assert runtime(module) != before
