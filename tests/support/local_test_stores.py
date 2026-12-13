"""Load the local-store command from this checkout."""

import importlib.util
from pathlib import Path


_SCRIPT = Path(__file__).resolve().parents[2] / "infra/scripts/local-test-stores.py"


_spec = importlib.util.spec_from_file_location("local_test_stores", _SCRIPT)


local = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(local)
