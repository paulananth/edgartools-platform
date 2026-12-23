"""The derived build starts no more workers than the free memory holds at what each of its workers was measured to use."""
import pytest

import load_jobs


@pytest.mark.parametrize("free, workers", [(5.5, 2), (12.0, 7), (1.0, 1), (None, 1)])
def test_each_derive_worker_has_the_memory_it_uses(free, workers, monkeypatch):
    monkeypatch.setattr(load_jobs, "free_gb", lambda: free)
    monkeypatch.setattr(load_jobs.os, "cpu_count", lambda: 8)
    assert load_jobs.derive_workers(beside=1) == workers  # a share is left for the build running beside it
