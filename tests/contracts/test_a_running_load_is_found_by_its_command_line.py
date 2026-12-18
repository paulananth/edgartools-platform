"""A load that runs is found from its command line, as the worker container lists it: the driver, and the workers it started."""

import load_jobs

DRIVER = ("python -c import sys; from bezalel.cli import main; sys.exit(main()) load --source sec.nport.security "
          "--target mastering --capture /captures/x --workers 8 --bundles 1")
WORKER = ("/opt/venv/bin/python -c from bezalel.cli import main; raise SystemExit(main()) rules run --source sec.nport.security "
          "--target mastering --work-run-id 1")


def listing(*rows):
    return "\n".join(f"{pid:>6} {ppid:>6} 00:00:10 1024 {args}" for pid, ppid, args in rows)


def test_a_load_is_found_with_its_workers_and_its_children():
    ps = listing((90, 65, DRIVER), (180, 90, WORKER), (181, 90, "sleep 5"), (300, 1, "python other.py"))
    assert load_jobs.load_workers(ps, "sec.nport.security", "mastering") == 8
    assert set(load_jobs.load_pids(ps, "sec.nport.security", "mastering")) == {90, 180, 181}


def test_another_target_of_the_same_source_is_not_that_load():
    ps = listing((90, 65, DRIVER))
    assert load_jobs.load_workers(ps, "sec.nport.security", "silver") is None
    assert not load_jobs.load_pids(ps, "sec.nport.security", "silver")
