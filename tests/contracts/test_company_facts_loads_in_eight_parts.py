"""Company facts load in eight parts: every dated folder, today's and any later one, is in
exactly one part, so a split never leaves a delivery out or loads one twice."""

import datetime
import fnmatch
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills" / "data-operations" / "scripts"))

import load_jobs  # noqa: E402

SOURCE = ROOT / "arks" / "finance" / "sources" / "sec.company-facts" / "inputs.yaml"
JOBS = ROOT / "arks" / "finance" / "rules" / "load-jobs.finance.yaml"


def parts():
    chain = load_jobs.jobs_file(JOBS)
    return [one for one in chain["subpipelines"] if one.get("source") == "sec.company-facts"]


def dated_folders():
    day = datetime.date(2010, 1, 1)
    while day < datetime.date(2040, 1, 1):
        yield f"daily-{day:%Y%m%d}"
        day += datetime.timedelta(days=1)


def test_the_source_has_eight_parts_of_two_workers():
    held = parts()
    assert len(held) == 8
    assert {one.get("workers") for one in held} == {2}


def test_every_dated_folder_is_in_exactly_one_part():
    inputs = yaml.safe_load(SOURCE.read_text())["inputs"]
    taken_by = {name: [one["name"] for one in parts() if name in one["input"]] for name in inputs}
    assert all(len(names) == 1 for names in taken_by.values()), taken_by  # an input no part names is a delivery never loaded
    patterns = {name: entry["folders"].split("/")[-1] for name, entry in inputs.items() if "folders" in entry}
    for folder in dated_folders():
        matching = [name for name, pattern in patterns.items() if fnmatch.fnmatchcase(folder, pattern)]
        assert len(matching) == 1, (folder, matching)


def test_a_part_keeps_the_capture_run_the_whole_source_was_loaded_under():
    assert {one["capture_run"] for one in parts()} == {"fresh-v1-company-facts"}


def test_the_parts_are_taken_one_after_another_because_they_share_a_source_and_target():
    subpipelines = load_jobs.load_jobs()
    names = {one["name"] for one in parts()}
    first = sorted(names)[0]
    assert load_jobs.ready(subpipelines, set(), set(), set(), len(subpipelines), among=names) == [first]
    assert load_jobs.ready(subpipelines, set(), {first}, set(), len(subpipelines), among=names) == []
