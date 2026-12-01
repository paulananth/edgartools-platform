import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/data-operations/scripts"))
import capture_folders  # noqa: E402


@pytest.fixture(autouse=True)
def no_bucket(monkeypatch):
    """A unit test reaches no real bucket: one that resolves an `s3://` captures folder hands in its own fake."""
    def refused():
        raise AssertionError("a unit test listed a real S3 bucket: patch capture_folders.s3_client with a fake")
    monkeypatch.setattr(capture_folders, "s3_client", refused)
