"""A run's worker names the capture run of the load that drives it, so its part counts it whether or not its driver still
runs: a worker whose driver is gone, and the driver of the part restarted beside it, are both the part's."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills" / "data-operations" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import load_jobs  # noqa: E402
import pytest  # noqa: E402
from test_load_recovery import Recorded, capture, loader  # noqa: E402

from bezalel.rules import loading  # noqa: E402
from tests.support.patching import checked  # noqa: E402


class AtGrainRun(Recorded):
    """A target at grain `run`: one worker process does a run's steps, and each worker command is kept."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.workers, self.issued = 2, []  # the worker count a driver passes on, and the worker commands it issues

    def __call__(self, duty, *args):
        if args[:2] == ("rules", "run") and "--work-run-id" in args:
            self.issued.append(args)
            return json.dumps({"run": {"state": "complete"}})
        return super().__call__(duty, *args)


def worker_commands(tmp_path, monkeypatch, *, force=False):
    """The worker commands a load of capture run `r1` issues: it finishes a run left open, and a forced load submits one more."""
    commands = AtGrainRun(open_runs=[("old-1", "example", "by_letter", "waiting")], processed=set() if force else {"letters/a.json"})
    found = loader(tmp_path, monkeypatch, commands)
    frozen = {"body": {"bookkeeping": {"targets": {"by_letter": {"grain": "run", "steps": [{"name": "read"}]}}}}}
    checked(monkeypatch, loading, "Artifacts", lambda: type("Frozen", (), {"json": lambda self, ref: frozen})())
    found.load(capture=capture(tmp_path / "c", "letters/a.json"), capture_run="r1", as_of="2026-10-25T00:00:00Z", facts=[],
               run_files=[], force=force)
    return [" ".join(("python -c from bezalel.cli import main; raise SystemExit(main())", *worker)) for worker in commands.issued]


DRIVER = ("python -c from bezalel.cli import main; sys.exit(main()) load --source example --target by_letter --capture /c "
          "--capture-run {run} --workers 2")


def listing(*rows):
    """`ps -Ao pid,ppid,time,rss,args`, each process holding 1 GB."""
    return "\n".join(f"{pid} {ppid} 0:01.0 1048576 {args}" for pid, ppid, args in rows)


def held(ps, run):
    return load_jobs.held_gb(ps, "example", "by_letter", runs={run})


@pytest.mark.parametrize("force, issued", [(False, 1), (True, 2)])
def test_a_worker_whose_driver_is_gone_is_counted_for_its_part_before_and_after_the_part_restarts(tmp_path, monkeypatch, force, issued):
    workers = worker_commands(tmp_path, monkeypatch, force=force)
    assert len(workers) == issued
    for worker in workers:
        assert " --workers 2 " in worker
        orphaned = [(300, 1, worker), (301, 300, "python pool worker")]
        restarted = [(400, 1, DRIVER.format(run="r1")), (401, 400, worker)]
        sibling = [(500, 1, DRIVER.format(run="r2")), (501, 500, "python pool worker")]

        assert held(listing(*orphaned, *sibling), "r1") == 2.0
        assert held(listing(*orphaned, *restarted, *sibling), "r1") == 4.0
        assert held(listing(*orphaned, *restarted, *sibling), "r2") == 2.0
        assert load_jobs.load_driver(listing(*orphaned, *restarted), "example", "by_letter", runs={"r1"}) == (400, 2)
        assert load_jobs.outside_loads([], listing(*orphaned)) == set()
