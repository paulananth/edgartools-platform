import os
import sys
from pathlib import Path

import pytest

# The load jobs list the captures folder as they are read: a test names its own, never this machine's.
os.environ["CAPTURES"] = "/nonexistent/contract-test-captures"
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/data-operations/scripts"))
import capture_folders  # noqa: E402


@pytest.fixture(autouse=True)
def no_bucket(monkeypatch):
    """A core contract reaches no real bucket: one that resolves an `s3://` captures folder hands in its own fake."""
    def refused():
        raise AssertionError("a core contract listed a real S3 bucket: patch capture_folders.s3_client with a fake")
    monkeypatch.setattr(capture_folders, "s3_client", refused)

