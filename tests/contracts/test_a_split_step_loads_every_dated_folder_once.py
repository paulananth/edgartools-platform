"""A step split into parts that run together: every dated folder, today's and any later one, is in exactly one part, so a
split never leaves a delivery out or loads one twice."""

import datetime
import fnmatch
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills" / "data-operations" / "scripts"))

import load_jobs  # noqa: E402

ARK = ROOT / "arks" / "finance"
JOBS = ARK / "rules" / "load-jobs.finance.yaml"
# (source, target): how many parts, and the inputs of the source other steps take.
SPLIT = {("sec.company-facts", "silver"): (8, ()), ("sec.ownership", "mastering"): (4, ()), ("sec.ownership", "silver"): (4, ()),
         ("sec.ownership", "security_symbols"): (4, ()), ("sec.filing", "insider"): (4, ("all-76230", "daily", "named"))}
pytestmark = pytest.mark.parametrize(("source", "target"), SPLIT)


def parts(source, target):
    return [one for one in load_jobs.jobs_file(JOBS)["subpipelines"] if (one.get("source"), one.get("target")) == (source, target)]


def inputs(source, target):
    held = yaml.safe_load((ARK / "sources" / source / "inputs.yaml").read_text())["inputs"]
    return {name: entry for name, entry in held.items() if name not in SPLIT[source, target][1]}


def dated_folders():
    day = datetime.date(2010, 1, 1)
    while day < datetime.date(2040, 1, 1):
        yield f"daily-{day:%Y%m%d}"
        day += datetime.timedelta(days=1)


def test_every_input_is_in_exactly_one_part(source, target):
    held = parts(source, target)
    assert len(held) == SPLIT[source, target][0]
    taken_by = {name: [one["name"] for one in held if name in one["input"]] for name in inputs(source, target)}
    assert all(len(names) == 1 for names in taken_by.values()), taken_by  # an input no part names is a delivery never loaded


def test_every_dated_folder_is_in_exactly_one_input(source, target):
    patterns = {name: entry["folders"].split("/")[-1] for name, entry in inputs(source, target).items()
                if entry.get("folders", "").split("/")[-1].startswith("daily-")}
    for folder in dated_folders():
        matching = [name for name, pattern in patterns.items() if fnmatch.fnmatchcase(folder, pattern)]
        assert len(matching) == 1, (folder, matching)


def test_the_parts_share_one_capture_label(source, target):
    label, = {one["capture_run"] for one in parts(source, target)}
    assert label.startswith("fresh-v1-")


def test_the_parts_are_taken_together(source, target):
    subpipelines = load_jobs.load_jobs()
    names = {one["name"] for one in parts(source, target)}
    done = {one["name"] for one in subpipelines} - names  # what they wait for has run
    assert sorted(load_jobs.ready(subpipelines, done, set(), set(), len(subpipelines), among=names)) == sorted(names)
