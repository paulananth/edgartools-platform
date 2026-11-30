"""A running load's limits: what a value may state, how it is read and set, and the rule that scales the database's workers."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills/data-operations/scripts"))
import load_limits  # noqa: E402
import load_scale  # noqa: E402

STEPS = [{"name": "company", "lane": "A"}, {"name": "person", "lane": "P"}]


@pytest.mark.parametrize("value", ['{}', '{"store_workers": 12, "steps": {"company": 2}, "paused_lanes": ["P"], "drain": true}'])
def test_a_stated_limit_is_read_as_it_is_written(value):
    assert load_limits.parse(value, STEPS) == json.loads(value)


@pytest.mark.parametrize("value, why", [
    ("not json", "not JSON"),
    ("[1]", "not a JSON object"),
    ('{"workers": 4}', "unknown key workers"),
    ('{"store_workers": 0}', "store_workers is not a positive whole number"),
    ('{"store_workers": 2.5}', "store_workers is not a positive whole number"),
    ('{"store_workers": true}', "store_workers is not a positive whole number"),
    ('{"steps": {"nobody": 2}}', "no step named nobody"),
    ('{"steps": {"company": "2"}}', "the workers of company is not a positive whole number"),
    ('{"paused_lanes": ["Z"]}', "no lane named Z"),
    ('{"drain": "yes"}', "drain is not true or false"),
])
def test_a_value_that_names_anything_wrong_is_refused_with_its_reason(value, why):
    with pytest.raises(ValueError, match=why):
        load_limits.parse(value, STEPS)


class Parameters:
    def __init__(self, value="{}"):
        self.value, self.version, self.written = value, 1, []

    def get_parameter(self, Name):
        return {"Parameter": {"Value": self.value, "Version": self.version}}

    def put_parameter(self, Name, Value, Type, Overwrite):
        self.value, self.version = Value, self.version + 1
        self.written.append(json.loads(Value))
        return {"Version": self.version}


def test_set_changes_only_what_it_names_and_refuses_a_wrong_name_without_writing(capsys):
    held = Parameters('{"store_workers": 8, "paused_lanes": ["P"]}')
    assert load_limits.main(["set", "--step", "company=3", "--resume", "P", "--pause", "A"], client=lambda: held) == 0
    assert held.written == [{"store_workers": 8, "steps": {"company": 3}, "paused_lanes": ["A"]}]
    assert load_limits.main(["set", "--unset-step", "company", "--drain"], client=lambda: held) == 0
    assert held.written[-1] == {"store_workers": 8, "paused_lanes": ["A"], "drain": True}
    assert load_limits.main(["set", "--clear"], client=lambda: held) == 0 and held.written[-1] == {}
    assert load_limits.main(["set", "--step", "nobody=3"], client=lambda: held) == 1 and len(held.written) == 3
    assert "no step named nobody" in capsys.readouterr().err


def test_limits_that_cannot_be_read_are_never_overwritten(capsys):
    def broken():
        raise RuntimeError("an address")

    assert load_limits.main(["set", "--store-workers", "4"], client=broken) == 1
    assert "cannot be read" in capsys.readouterr().err
    assert load_limits.read("ssm:/x", broken) is None


ROOMY = {"idle": 60.0, "wait": 3.0, "locks": 0.0}
SPARE = {"cpu": 0.4, "memory": 0.3}
FULL = {"in_use": 8, "limit": 8}


@pytest.mark.parametrize("database, task, store, limit, new", [
    (ROOMY, SPARE, FULL, 8, 10),
    (ROOMY, SPARE, FULL, 16, None),  # the ceiling
    (ROOMY, SPARE, {"in_use": 5, "limit": 8}, 8, None),  # the limit holds nothing back
    (ROOMY, {"cpu": 0.9, "memory": 0.3}, FULL, 8, None),
    (ROOMY, {"cpu": 0.4, "memory": 0.9}, FULL, 8, None),
    (ROOMY, None, FULL, 8, None),
    ({"idle": 30.0, "wait": 3.0, "locks": 0.0}, SPARE, FULL, 8, None),  # between: left as it is
    ({"idle": 10.0, "wait": 3.0, "locks": 0.0}, SPARE, FULL, 8, 6),
    ({"idle": 60.0, "wait": 20.0, "locks": 0.0}, None, None, 8, 6),  # busy lowers it whatever else is unread
    ({"idle": 60.0, "wait": 3.0, "locks": 4.0}, SPARE, FULL, 3, 2),  # the floor
    ({"idle": 5.0, "wait": 3.0, "locks": 0.0}, SPARE, FULL, 2, None),
    (None, SPARE, FULL, 8, None),
    (ROOMY, SPARE, FULL, None, None),
])
def test_the_database_limit_follows_the_database_and_the_task(database, task, store, limit, new):
    assert load_scale.suggest(database, task, store, limit)[0] == new


def test_the_telemetry_reading_is_the_mean_of_its_last_two_rows():
    text = "\n".join(f"  at_et=11-30 14:0{n}  cpu_user_pct=1  cpu_wait_pct={n}  cpu_idle_pct={n}0  waiting_on_locks_mean={n}.0" for n in (1, 2, 4))
    assert load_scale.telemetry_reading("== telemetry (3)\n" + text) == {"idle": 30.0, "wait": 3.0, "locks": 3.0}
    assert load_scale.telemetry_reading("== telemetry (0)\n") is None


class Logs:
    def __init__(self, store_line, task):
        self.store_line, self.task = store_line, task

    def get_paginator(self, name):
        return self

    def paginate(self, logGroupName, **filters):
        message = self.store_line if logGroupName == load_scale.LOG_GROUP else json.dumps(self.task)
        return [{"events": [{"timestamp": 1, "message": message}]}]


def test_one_reading_writes_the_new_limit_and_keeps_the_others_and_only_says_it_without_apply():
    held = Parameters('{"paused_lanes": ["F"]}')
    logs = Logs("chain-r.log: 11-30 14:00:00 ET store hosted: 8 of 8 workers in use; rows written a minute: none",
                {"CpuUtilized": 4000, "CpuReserved": 16000, "MemoryUtilized": 4000, "MemoryReserved": 32000})
    said, clients = [], {"logs": logs, "ssm": held}
    load_scale.once("r", False, clients, database=lambda: ROOMY, say=said.append)
    assert held.written == [] and "would go from 8 to 10" in said[-1]
    load_scale.once("r", True, clients, database=lambda: ROOMY, say=said.append)
    assert held.written == [{"paused_lanes": ["F"], "store_workers": 10}] and "from 8 to 10" in said[-1]
    load_scale.once("r", True, clients, database=lambda: None, say=said.append)
    assert len(held.written) == 1 and "stays 10" in said[-1]
