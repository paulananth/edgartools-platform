"""An invented kind and matching profile reach the configured MDM catalog."""

import copy
import os
import subprocess
import shutil
import sys

from bezalel.mdm import catalog
from bezalel.rules import files
from tests.support.kinds import write_catalog


def test_invented_kind_and_profile_are_loaded_without_engine_edits(tmp_path):
    body = copy.deepcopy(catalog.CATALOG)
    body["kinds"].append("invented-kind")
    body["profiles"]["invented-profile"] = ["invented-kind"]
    shutil.copytree(files.ROOT, tmp_path, dirs_exist_ok=True)
    write_catalog(tmp_path, body)
    program = '''
from bezalel.mdm.evidence import ENTITY_TYPES, PROFILE_ENTITY_TYPES, assertion, validate_assertion
assert "invented-kind" in ENTITY_TYPES
assert PROFILE_ENTITY_TYPES["invented-profile"] == {"invented-kind"}
body = assertion(source_code="invented-source", record_key="invented-key", publication_key="invented-delivery",
                 revision=1, effective_at=None, kind="invented-kind", fields={})
validate_assertion(body)
'''
    result = subprocess.run([sys.executable, "-c", program], env={**os.environ, "BEZALEL_RULES_ROOT": str(tmp_path)},
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
