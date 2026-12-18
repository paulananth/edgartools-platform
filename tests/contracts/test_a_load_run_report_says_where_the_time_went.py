"""`run_report.py` reads a load's state file and says, from what it measured, where the run's time went: each subpipeline's time and
rate, the lanes' idle time, and the seven wastes' signals."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills" / "performance-tuning" / "scripts"))

import run_report  # noqa: E402

LOG = """\
12-18 09:00:00 ET load begins
12-18 09:00:05 ET small taken by lane 1
12-18 09:00:05 ET big taken by lane 2
12-18 09:00:35 ET small done: Done: 0 documents loaded, 30 already loaded before; sampled peak 0.1 GB
12-18 09:00:36 ET limits refused: version ab12: no subpipeline named gone; the last ones stand
12-18 09:00:40 ET late taken by lane 1
12-18 09:10:05 ET big done: Done: 0 documents loaded, 9000 already loaded before, in 10 deliveries; sampled peak 0.5 GB
12-18 09:10:40 ET late done: Done: 4 documents loaded, 0 already loaded before, in 2 deliveries; sampled peak 0.2 GB
12-18 09:10:41 ET broken failed: attempt 1 stopped
"""


def report():
    return run_report.read(LOG.splitlines(), lanes=2)


def test_each_subpipeline_has_its_seconds_its_documents_and_its_rate_a_delivery():
    rows = {row["name"]: row for row in report()["subpipelines"]}
    assert rows["small"]["seconds"] == 30 and rows["small"]["already"] == 30 and rows["small"]["new"] == 0
    assert rows["big"]["seconds"] == 600 and rows["big"]["deliveries"] == 10 and rows["big"]["seconds_a_delivery"] == 60
    assert rows["late"]["new"] == 4 and rows["late"]["waited"] == 40  # taken 40 s after the load began


def test_the_run_names_its_longest_subpipeline_and_the_lane_seconds_nothing_used():
    run = report()
    assert run["wall"] == 641 and run["longest"] == "big"
    assert run["busy"] == 30 + 600 + 600  # a lane-second a subpipeline held
    assert run["idle"] == 2 * 641 - run["busy"]


def test_the_wastes_are_said_from_what_was_measured():
    waste = report()["wastes"]
    assert waste["over-processing"] == "630 of 1230 subpipeline seconds (51%) loaded no new document"
    assert waste["defects"] == ["limits refused: version ab12: no subpipeline named gone; the last ones stand",
                                "broken failed: attempt 1 stopped", "late loaded 4 new documents"]


FINISH = """\
12-18 10:00:00 ET load begins
12-18 10:00:00 ET lookups start
12-18 10:00:00 ET derived start
12-18 10:00:00 ET links start
12-18 10:00:03 ET lookups rc=0
12-18 10:00:16 ET links rc=0
12-18 10:47:09 ET derived rc=0
12-18 10:47:09 ET finish took 47.2 min
12-18 10:47:09 ET chain done
"""


def test_each_finish_build_has_its_seconds_and_its_exit():
    finish = {row["name"]: row for row in run_report.read(FINISH.splitlines())["finish"]}
    assert finish == {"lookups": {"name": "lookups", "seconds": 3, "rc": 0},
                      "links": {"name": "links", "seconds": 16, "rc": 0},
                      "derived": {"name": "derived", "seconds": 2829, "rc": 0}}
