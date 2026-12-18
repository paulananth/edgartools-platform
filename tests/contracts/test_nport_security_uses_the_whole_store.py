"""N-PORT security is the largest master load and every other N-PORT source waits for it, so it starts with the workers
of the whole store (eight), not the two every subpipeline gets by default."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills" / "data-operations" / "scripts"))

import load_jobs  # noqa: E402

STORE_WORKERS = 8


def test_nport_security_asks_for_the_workers_of_the_whole_store():
    chain = load_jobs.jobs_file(ROOT / "arks" / "finance" / "rules" / "load-jobs.finance.yaml")
    by_name = {one["name"]: one for one in chain["subpipelines"]}
    assert by_name["nport-security"].get("workers") == STORE_WORKERS
    assert by_name["nport-security-silver"].get("workers", 2) < STORE_WORKERS  # the sources that wait keep their own count
