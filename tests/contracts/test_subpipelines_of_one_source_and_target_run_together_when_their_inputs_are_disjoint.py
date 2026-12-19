"""Subpipelines of one source and target run in turn unless each one states `concurrent: true` and their capture runs are
disjoint. A running load is named by its capture run beside its source and target, so the processes, memory and errors of two
such subpipelines are told apart."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills" / "data-operations" / "scripts"))

import load_jobs  # noqa: E402


def part(name, runs, concurrent=True):
    return {"name": name, "source": "s", "target": "t", "priority": 2, "minutes": 10, "concurrent": concurrent,
            "deliveries": [{"capture_run": run} for run in runs]}


def pick(subpipelines, running=(), busy=()):
    return load_jobs.ready(subpipelines, set(), set(running), set(), len(subpipelines), set(busy))


def test_parts_that_state_concurrent_with_disjoint_runs_are_taken_together():
    parts = [part("a", ["r1"]), part("b", ["r2"])]
    assert sorted(pick(parts)) == ["a", "b"]
    assert pick(parts, running={"a"}) == ["b"]


def test_parts_that_do_not_state_concurrent_are_taken_in_turn():
    parts = [part("a", ["r1"], concurrent=False), part("b", ["r2"], concurrent=False)]
    assert len(pick(parts)) == 1
    assert pick(parts, running={"a"}) == []
    assert pick([part("a", ["r1"]), part("b", ["r2"], concurrent=False)], running={"a"}) == []


def test_parts_that_share_a_capture_run_are_taken_in_turn():
    parts = [part("a", ["r1", "shared"]), part("b", ["shared"])]
    assert len(pick(parts)) == 1
    assert pick(parts, running={"a"}) == []


def test_a_load_running_outside_this_one_holds_its_source_and_target_whatever_its_run():
    """What the outside load states is not known here, so a disjoint capture run is no consent: only subpipelines this scheduler holds
    run together."""
    parts = [part("b", ["r2"])]
    assert pick(parts, busy={("s", "t")}) == []


LISTING = "\n".join([
    "100 1 0:01.0 1048576 /usr/bin/python -c from bezalel.cli import main; sys.exit(main()) load --source s --target t --capture /c/r1 --capture-run r1 --workers 2",
    "101 100 0:02.0 2097152 python worker",
    "200 1 0:03.0 4194304 /usr/bin/python -c from bezalel.cli import main; sys.exit(main()) load --source s --target t --capture /c/r2 --capture-run r2 --workers 3",
    "201 200 0:04.0 3145728 python worker",
])


def test_the_processes_of_one_of_two_running_parts_are_told_apart_by_its_capture_run():
    assert sorted(load_jobs.load_pids(LISTING, "s", "t", runs={"r1"})) == [100, 101]
    assert sorted(load_jobs.load_pids(LISTING, "s", "t", runs={"r2"})) == [200, 201]
    assert load_jobs.load_driver(LISTING, "s", "t", runs={"r2"}) == (200, 3)
    assert load_jobs.load_workers(LISTING, "s", "t", runs={"r1"}) == 2
    assert load_jobs.held_gb(LISTING, "s", "t", runs={"r1"}) == 3.0  # 1 GB driver + 2 GB worker of part r1


def test_a_worker_naming_no_capture_run_belongs_only_to_the_part_that_started_it():
    """A run's workers name the source, target and work run, not the capture run: they belong to the driver that started them,
    never to a sibling part, so moving one part never signals the other's workers."""
    workers = LISTING + "\n" + "\n".join([
        "102 100 0:01.0 1048576 /usr/bin/python -m bezalel rules run --source s --target t --work-run-id w1 --workers 2",
        "202 200 0:01.0 1048576 /usr/bin/python -m bezalel rules run --source s --target t --work-run-id w2 --workers 3"])
    assert sorted(load_jobs.load_pids(workers, "s", "t", runs={"r1"})) == [100, 101, 102]
    assert sorted(load_jobs.load_pids(workers, "s", "t", runs={"r2"})) == [200, 201, 202]


def test_a_subpipeline_with_no_runs_named_is_every_load_of_its_source_and_target():
    assert sorted(load_jobs.load_pids(LISTING, "s", "t")) == [100, 101, 200, 201]


def test_the_error_blocks_of_one_part_are_told_apart_by_its_capture_run(tmp_path):
    from bezalel.rules import error_log

    log = tmp_path / "errors.log"
    log.write_text("")
    start = error_log.position(log)
    log.write_text("$ bezalel load --source s --target t --capture-run r1 --workers 2\nboom one\n"
                   "$ bezalel load --source s --target t --capture-run r2 --workers 2\nboom two\n")
    text = load_jobs.errors_since(log, start, "s", "t", runs={"r2"})
    assert "boom two" in text and "boom one" not in text


def listing(*runs):
    """A `ps -Ao args` listing of loads of source `s` and target `t`, one for each capture run (None: a load that names none)."""
    return "\n".join("python -c import sys; from bezalel.cli import main; sys.exit(main()) load --source s --target t --capture /c"
                     + (f" --capture-run {run}" if run else "") for run in runs)


def test_a_load_of_a_subpipeline_this_load_runs_is_not_an_outside_load():
    own = [part("a", ["r1"])]
    assert load_jobs.external_loads(own, listing("r1")) == set()
    assert load_jobs.external_loads(own, listing("r1", "r9")) == {("s", "t")}
    assert load_jobs.external_loads(own, listing(None)) == {("s", "t")}
    assert load_jobs.external_loads([], listing("r1")) == {("s", "t")}


def test_each_outside_load_of_one_source_and_target_holds_its_own_lane():
    """Two outside loads of one pair are two loads; a load's wrapper and its own process (one capture run) are one."""
    assert len(load_jobs.outside_loads([], listing("r1", "r2"))) == 2
    assert len(load_jobs.outside_loads([], listing("r1", "r1"))) == 1
    assert len(load_jobs.outside_loads([part("a", ["r1"])], listing("r1", "r2"))) == 1
    assert load_jobs.external_loads([], listing("r1", "r2")) == {("s", "t")}


def test_a_lane_is_held_by_each_subpipeline_this_load_runs_and_by_each_outside_load():
    assert load_jobs.free_slots(4, own=2, outside=1) == 1
    assert load_jobs.free_slots(4, own=0, outside=1) == 3
    assert load_jobs.free_slots(4, own=3, outside=0) == 1
