"""A running load's limits: what a value may state, how it is read and set, and the rule that scales the database's workers."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills/data-operations/scripts"))
import load_limits  # noqa: E402
import load_scale  # noqa: E402

STEPS = [{"name": "company"}, {"name": "person"}]


@pytest.mark.parametrize("value", ['{}', '{"store_workers": 12, "lanes": 16, "steps": {"company": 2}, "paused_lanes": ["2"], "drain": true}'])
def test_a_stated_limit_is_read_as_it_is_written(value):
    assert load_limits.parse(value, STEPS) == json.loads(value)


@pytest.mark.parametrize("value, why", [
    ("not json", "not JSON"),
    ("[1]", "not a JSON object"),
    ('{"workers": 4}', "unknown key workers"),
    ('{"store_workers": 0}', "store_workers is not a positive whole number"),
    ('{"lanes": 0}', "lanes is not a positive whole number"),
    ('{"store_workers": 2.5}', "store_workers is not a positive whole number"),
    ('{"store_workers": true}', "store_workers is not a positive whole number"),
    ('{"steps": {"nobody": 2}}', "no subpipeline named nobody"),
    ('{"steps": {"company": "2"}}', "the workers of company is not a positive whole number"),
    ('{"paused_lanes": ["Z"]}', "no lane named Z"),
    ('{"paused_lanes": ["0"]}', "no lane named 0"),
    ('{"drain": "yes"}', "drain is not true or false"),
    ('{"reason": ""}', "reason is not a text"),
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
    held = Parameters('{"store_workers": 8, "paused_lanes": ["2"]}')
    assert load_limits.main(["set", "--step", "company=3", "--resume", "2", "--pause", "1", "--reason", "hold 1"],
                            client=lambda: held) == 0
    assert held.written == [{"store_workers": 8, "steps": {"company": 3}, "paused_lanes": ["1"], "reason": "hold 1"}]
    assert load_limits.main(["set", "--unset-step", "company", "--drain", "--reason", "end it"], client=lambda: held) == 0
    assert held.written[-1] == {"store_workers": 8, "paused_lanes": ["1"], "drain": True, "reason": "end it"}
    assert load_limits.main(["set", "--clear"], client=lambda: held) == 0 and held.written[-1] == {}
    assert load_limits.main(["set", "--step", "nobody=3"], client=lambda: held) == 1 and len(held.written) == 3
    assert "no subpipeline named nobody" in capsys.readouterr().err


@pytest.mark.parametrize("before, change", [
    ('{"store_workers": 10}', ["--store-workers", "8"]),
    ('{}', ["--store-workers", "6"]),  # under the rule's 8
    ('{}', ["--step", "company=1"]),  # under the load jobs file's workers
    ('{"steps": {"company": 6}}', ["--unset-step", "company"]),
    ('{"store_workers": 12}', ["--clear"]),
    ('{"lanes": 16}', ["--lanes", "4"]),
    ('{}', ["--lanes", "4"]),  # under the rule's 8
    ('{}', ["--pause", "1"]),
    ('{}', ["--drain"]),
])
def test_scaling_down_is_refused_without_a_reason_and_written_with_one(before, change, capsys):
    held = Parameters(before)
    assert load_limits.main(["set", *change], client=lambda: held) == 1 and held.written == []
    assert "needs --reason" in capsys.readouterr().err
    assert load_limits.main(["set", *change, "--reason", "database out of memory"], client=lambda: held) == 0
    assert held.written[-1]["reason"] == "database out of memory"
    assert "(reason: database out of memory)" in capsys.readouterr().out


@pytest.mark.parametrize("before, change", [
    ('{}', ["--store-workers", "12"]),
    ('{}', ["--lanes", "16"]),
    ('{}', ["--step", "company=8"]),
    ('{"paused_lanes": ["1"], "reason": "held"}', ["--resume", "1"]),
    ('{"store_workers": 6, "reason": "busy"}', ["--clear"]),
])
def test_scaling_up_needs_no_reason_and_carries_none_over(before, change):
    held = Parameters(before)
    assert load_limits.main(["set", *change], client=lambda: held) == 0
    assert "reason" not in held.written[-1]


def test_limits_that_cannot_be_read_are_never_overwritten(capsys):
    def broken():
        raise RuntimeError("an address")

    assert load_limits.main(["set", "--store-workers", "4"], client=broken) == 1
    assert "cannot be read" in capsys.readouterr().err
    assert load_limits.read("ssm:/x", broken) is None


ROOMY = {"idle": 60.0, "wait": 3.0, "locks": 0.0}
BUSY = {"idle": 10.0, "wait": 3.0, "locks": 0.0}
WAITING = {"idle": 60.0, "wait": 20.0, "locks": 0.0}
LOCKS = {"idle": 60.0, "wait": 3.0, "locks": 4.0}
SPARE = {"cpu": 0.4, "memory": 0.3}
FULL = {"in_use": 8, "limit": 8}


@pytest.mark.parametrize("database, task, store, limit, new", [
    ([ROOMY, ROOMY], SPARE, FULL, 8, 10),
    ([{"idle": 26.0, "wait": 12.0, "locks": 2.0}] * 2, SPARE, FULL, 8, 10),  # not busy and room: up comes first
    ([ROOMY, ROOMY], SPARE, FULL, 16, None),  # the ceiling
    ([ROOMY, ROOMY], SPARE, {"in_use": 5, "limit": 8}, 8, None),  # the limit holds nothing back
    ([ROOMY, ROOMY], {"cpu": 0.9, "memory": 0.3}, FULL, 8, None),
    ([ROOMY, ROOMY], {"cpu": 0.4, "memory": 0.9}, FULL, 8, None),
    ([ROOMY, ROOMY], None, FULL, 8, None),
    ([{"idle": 20.0, "wait": 3.0, "locks": 0.0}] * 2, SPARE, FULL, 8, None),  # not busy, no room: left as it is
    ([ROOMY, BUSY], SPARE, FULL, 8, None),  # one busy reading is no reason to lower
    ([BUSY, ROOMY], SPARE, FULL, 8, None),
    ([BUSY], SPARE, FULL, 8, None),
    ([BUSY, BUSY], SPARE, FULL, 8, 6),
    ([BUSY, WAITING], None, None, 8, 6),  # busy both times lowers it whatever else is unread
    ([LOCKS, LOCKS], SPARE, {"in_use": 3, "limit": 3}, 3, 2),  # the floor
    ([BUSY, BUSY], SPARE, FULL, 6, None),  # the last lowering is not yet in effect: 8 still in use
    ([ROOMY, ROOMY], SPARE, {"in_use": 12, "limit": 12}, 10, None),  # a store line taken under another limit
    ([BUSY, BUSY], SPARE, FULL, 2, None),
    (None, SPARE, FULL, 8, None),
    ([ROOMY, ROOMY], SPARE, FULL, None, None),
])
def test_the_database_limit_goes_up_first_and_down_only_for_a_reason_that_holds(database, task, store, limit, new):
    assert load_scale.suggest(database, task, store, limit)[0] == new


def test_a_lowering_names_both_readings_that_call_for_it():
    why = load_scale.suggest([BUSY, WAITING], SPARE, FULL, 8)[1]
    assert why == "database busy in two readings running: CPU 10% idle, then disk wait 20%"


def test_the_telemetry_reading_is_its_last_two_rows():
    text = "\n".join(f"  at_et=11-30 14:0{n}  cpu_user_pct=1  cpu_wait_pct={n}  cpu_idle_pct={n}0  waiting_on_locks_mean={n}.0" for n in (1, 2, 4))
    assert load_scale.telemetry_reading("== telemetry (3)\n" + text) == [
        {"idle": 20.0, "wait": 2.0, "locks": 2.0}, {"idle": 40.0, "wait": 4.0, "locks": 4.0}]
    assert load_scale.telemetry_reading("== telemetry (0)\n") is None


def logs_with_room():
    return Logs("chain-r.log: 11-30 14:00:00 ET store hosted: 8 of 8 workers in use; rows written a minute: none",
                {"CpuUtilized": 4000, "CpuReserved": 16000, "MemoryUtilized": 4000, "MemoryReserved": 32000})


def test_a_change_made_while_the_database_is_read_is_kept():
    held = Parameters("{}")

    def database():
        held.put_parameter("x", '{"drain": true, "reason": "end it"}', "String", True)
        return [ROOMY, ROOMY]

    load_scale.once("r", True, {"logs": logs_with_room(), "ssm": held}, database=database, say=lambda text: None)
    assert held.written[-1]["drain"] is True and held.written[-1]["store_workers"] == 10


def test_a_write_that_lands_over_another_one_says_so():
    class Raced(Parameters):
        def put_parameter(self, **change):
            self.version += 1  # someone else's write came between the reading and this one
            return super().put_parameter(**change)

    said = []
    load_scale.once("r", True, {"logs": logs_with_room(), "ssm": Raced("{}")}, database=lambda: [ROOMY, ROOMY], say=said.append)
    assert "was overwritten: set it again" in said[-1]


def test_clearing_recovers_a_value_that_cannot_be_read():
    held = Parameters("not json")
    assert load_limits.main(["set", "--clear"], client=lambda: held) == 0 and held.written == [{}]


class Logs:
    def __init__(self, store_line, task):
        self.store_line, self.task = store_line, task

    def get_paginator(self, name):
        return self

    def paginate(self, logGroupName, **filters):
        message = self.store_line if logGroupName == load_scale.LOG_GROUP else json.dumps(self.task)
        return [{"events": [{"timestamp": 1, "message": message}]}]


def test_one_reading_writes_the_new_limit_and_keeps_the_others_and_only_says_it_without_apply():
    held = Parameters('{"paused_lanes": ["6"]}')
    logs = Logs("chain-r.log: 11-30 14:00:00 ET store hosted: 8 of 8 workers in use; rows written a minute: none",
                {"CpuUtilized": 4000, "CpuReserved": 16000, "MemoryUtilized": 4000, "MemoryReserved": 32000})
    said, clients = [], {"logs": logs, "ssm": held}
    load_scale.once("r", False, clients, database=lambda: [ROOMY, ROOMY], say=said.append)
    assert held.written == [] and "would go from 8 to 10" in said[-1]
    load_scale.once("r", True, clients, database=lambda: [ROOMY, ROOMY], say=said.append)
    assert [(w["paused_lanes"], w["store_workers"]) for w in held.written] == [(["6"], 10)] and "from 8 to 10" in said[-1]
    assert "room" in held.written[-1]["reason"]
    load_scale.once("r", True, clients, database=lambda: None, say=said.append)
    assert len(held.written) == 1 and "stays 10" in said[-1]


def test_the_lanes_a_load_starts_with_are_the_ones_its_limits_state_and_none_when_they_state_none_or_cannot_be_read(tmp_path):
    limits = tmp_path / "limits.json"
    limits.write_text('{"lanes": 16}')
    assert load_limits.stated_lanes(str(limits), STEPS) == 16
    limits.write_text('{"store_workers": 24}')
    assert load_limits.stated_lanes(str(limits), STEPS) is None  # no lanes stated: the workers the load carries decide
    limits.write_text('{"lanes": 0}')
    assert load_limits.stated_lanes(str(limits), STEPS) is None  # a value no load follows
    assert load_limits.stated_lanes(str(tmp_path / "missing.json"), STEPS) is None
    assert load_limits.stated_lanes(None, STEPS) is None
