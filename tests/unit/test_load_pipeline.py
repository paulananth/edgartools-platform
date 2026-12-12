"""The load pipeline: the state machine runs readiness then the given steps one at a time; the worker runs each task."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "skills" / "data-operations" / "scripts"))
import activity_worker  # noqa: E402

MACHINE = REPO / "infra" / "load-pipeline" / "state-machine.asl.json"


class TimedOut(Exception):
    pass


class Client:
    """Step Functions as the worker sees it: hands out the queued tasks and records each report."""

    class exceptions:
        TaskTimedOut = TimedOut

    def __init__(self, inputs, give_up_after=None):
        self.queue = [{}] + [{"taskToken": f"t{i}", "input": json.dumps(x)} for i, x in enumerate(inputs)]
        self.reports, self.beats, self.give_up_after = [], 0, give_up_after

    def get_activity_task(self, activityArn, workerName):
        return self.queue.pop(0)

    def send_task_heartbeat(self, taskToken):
        self.beats += 1
        if self.give_up_after is not None and self.beats > self.give_up_after:
            raise TimedOut()

    def send_task_success(self, taskToken, output):
        self.reports.append(("success", taskToken, json.loads(output)))

    def send_task_failure(self, taskToken, error, cause):
        self.reports.append(("failure", taskToken, error))


class Process:
    """A command that runs for `waits` heartbeats, then exits with `code`."""

    def __init__(self, code, waits=0):
        self.code, self.waits, self.terminated = code, waits, False

    def wait(self, timeout=None):
        if self.terminated:
            return -15
        if self.waits and timeout is not None:
            self.waits -= 1
            raise subprocess.TimeoutExpired("x", timeout)
        return self.code

    def terminate(self):
        self.terminated = True


def test_the_worker_runs_readiness_then_a_step_and_reports_each_end():
    started = []
    codes = iter([Process(0, waits=2), Process(2), Process(0)])

    def start(argv):
        started.append([Path(a).name if a.endswith(".py") else a for a in argv[1:]])
        return next(codes)
    client = Client([{"action": "readiness"}, {"action": "step", "step": "company", "plan": True}, {"action": "finish"}])
    activity_worker.work(client, "arn", start, tasks=3)
    assert started == [["readiness.py"], ["load_jobs.py", "--only", "company", "--plan"], ["load_jobs.py", "--finish"]]
    assert client.beats == 2
    assert client.reports == [("success", "t0", {"exit": 0, "action": "readiness"}), ("failure", "t1", "Exit2"),
                              ("success", "t2", {"exit": 0, "action": "finish"})]


@pytest.mark.parametrize("task", [{}, {"action": "step"}, {"action": "step", "step": ""}, {"action": "load", "step": "x"}])
def test_a_task_of_another_shape_is_refused_and_runs_nothing(task):
    client = Client([task])
    activity_worker.work(client, "arn", lambda argv: pytest.fail("a refused task runs nothing"), tasks=1)
    assert client.reports == [("failure", "t0", "BadInput")]


def test_a_task_the_execution_gave_up_on_is_stopped():
    process = Process(0, waits=5)
    client = Client([{"action": "step", "step": "company"}], give_up_after=1)
    activity_worker.work(client, "arn", lambda argv: process, tasks=1)
    assert process.terminated and client.reports == []


def test_the_state_machine_runs_readiness_then_the_given_steps_in_order_and_stops_at_the_first_failure():
    """Measured on Step Functions Local: a Map of one at a time still started the step after a failed one, so the steps
    are a loop, and a failed step (no Catch, no Retry) ends the execution before the next starts."""
    machine = json.loads(MACHINE.read_text())
    states = machine["States"]
    assert machine["StartAt"] == "Readiness" and states["Readiness"]["Next"] == "Mode"
    assert states["Readiness"]["Parameters"] == {"action": "readiness"}
    assert [n for n, s in states.items() if s["Type"] in ("Map", "Parallel")] == ["Run lanes"]  # the steps' branch has none
    assert states["Start"]["Parameters"]["next"] == 0 and states["Start"]["Next"] == "More"
    assert states["More"]["Choices"] == [{"Variable": "$.next", "NumericLessThanPath": "$.count", "Next": "Step"}]
    step = states["Step"]
    assert step["Parameters"] == {"action": "step", "step.$": "States.ArrayGetItem($.steps, $.next)", "plan.$": "$.plan", "force.$": "$.force", "files.$": "$.files"}
    assert step["Next"] == "Advance" and "Catch" not in step and "Retry" not in step
    assert states["Advance"]["Parameters"]["next.$"] == "States.MathAdd($.next, 1)" and states["Advance"]["Next"] == "More"
    assert states["More"]["Default"] == "Finish?" and states["Finish?"]["Default"] == "Mirror?"
    assert states["Finish?"]["Choices"] == [{"Variable": "$.finish", "BooleanEquals": True, "Next": "Finish"}]
    assert states["Finish"]["Parameters"] == {"action": "finish"} and states["Finish"]["Next"] == "Mirror?"
    for task in (states["Readiness"], step, states["Finish"]):
        assert task["Resource"] == "${activity}" and task["HeartbeatSeconds"] > 2 * activity_worker.HEARTBEAT_SECONDS
    chain = __import__("edgar_warehouse.rules.files", fromlist=["files"]).combined(REPO / "rules" / "load-jobs.yaml")
    assert not [s["name"] for s in chain["subpipelines"] if f'"{s["name"]}"' in MACHINE.read_text()]


def test_every_variable_the_compose_file_requires_is_set_before_load_sh_first_runs_compose():
    """Compose reads every service's variables on any `up`: the emulator's `up` failed on the worker's activity, which
    exists only once the emulator answers ("required variable ACTIVITY_ARN is missing a value")."""
    import re

    required = set(re.findall(r"\$\{([A-Z_]+):\?", (MACHINE.parent / "compose.yml").read_text()))
    script = (MACHINE.parent / "load.sh").read_text()
    before = script[:script.index('"${compose[@]}" up')]
    set_before = set(re.findall(r"\b([A-Z_]+)=", before))
    assert required and not required - set_before, sorted(required - set_before)


def test_the_worker_s_client_points_at_the_emulator_the_compose_file_names(monkeypatch):
    """boto3 reads a service's endpoint from AWS_ENDPOINT_URL_<service id>, and Step Functions' id is SFN: a variable named
    for "stepfunctions" was ignored, so the worker called real AWS with the emulator's placeholder login."""
    pytest.importorskip("boto3")
    import boto3

    worker = yaml.safe_load((MACHINE.parent / "compose.yml").read_text())["services"]["worker"]["environment"]
    for name, value in worker.items():
        if name.startswith("AWS_") and "$" not in str(value):
            monkeypatch.setenv(name, str(value))
    assert boto3.client("stepfunctions").meta.endpoint_url == "http://localhost:8083"


def test_the_worker_runs_a_lane_and_names_the_loads_lanes_by_number(monkeypatch):
    client = Client([{"action": "lanes"}, {"action": "lane", "lane": "1", "plan": True}])
    started = []
    activity_worker.work(client, "arn", lambda argv: started.append(argv[2:]) or Process(0), tasks=2)
    assert started.pop(0) == ["--begin"]  # every wait checked and the start marked before the lanes
    lanes = client.reports[0][2]["lanes"]
    assert lanes == [str(n) for n in range(1, len(lanes) + 1)] and lanes
    assert started == [["--lane", "1", "--plan"]]


def test_the_worker_runs_as_many_tasks_at_once_as_it_has_pollers():
    """Every lane runs at once: one poller per lane, each running its task while the others run theirs."""
    import threading

    together = threading.Barrier(3, timeout=5)  # passes only when three tasks are running at the same time

    class Slow(Process):
        def wait(self, timeout=None):
            together.wait()
            return 0
    clients = [Client([{"action": "lane", "lane": lane}]) for lane in "ABC"]
    activity_worker.work_at_once(clients, "arn", lambda argv: Slow(0), tasks=1)
    assert [c.reports[0][0] for c in clients] == ["success"] * 3


def test_without_steps_the_state_machine_runs_every_lane_at_once_and_a_failed_lane_stops_no_other():
    """Measured on Step Functions Local: the three lanes started in the same second; with one failing, the other two ran
    to their end, then the execution failed and the finish did not run."""
    states = json.loads(MACHINE.read_text())["States"]
    assert next_state(states["Mode"], {"plan": False}) == "Lanes"
    assert states["Mode"]["Default"] == "Lanes" and states["Lanes"]["Parameters"] == {"action": "lanes", "plan.$": "$.plan", "force.$": "$.force", "files.$": "$.files"}
    run = states["Run lanes"]
    assert run["Type"] == "Map" and run["ItemsPath"] == "$.lanes.names" and run["MaxConcurrency"] == 1
    lane = run["Iterator"]["States"]["Lane"]
    assert lane["Parameters"] == {"action": "lane", "lane.$": "$.lane", "plan.$": "$.plan", "force.$": "$.force", "files.$": "$.files"} and "Retry" not in lane
    assert lane["Catch"] == [{"ErrorEquals": ["States.ALL"], "ResultPath": None, "Next": "Lane failed"}]
    assert run["Iterator"]["States"]["Lane failed"]["Parameters"]["failed"] is True
    assert states["Count"]["Parameters"]["failed.$"] == "States.ArrayContains($.results[*].failed, true)"
    assert states["Lanes ended"]["Choices"][0]["Next"] == "A lane failed" and states["Lanes ended"]["Default"] == "Finish?"
    for task in (states["Lanes"], lane):
        assert task["Resource"] == "${activity}" and task["HeartbeatSeconds"] > 2 * activity_worker.HEARTBEAT_SECONDS


def test_the_state_machine_names_no_step_so_the_load_jobs_file_alone_decides_what_runs():
    """What a lane runs is never fixed in the state machine: the loader reads the steps and their waits from the load jobs file
    in the image at run time."""
    text = MACHINE.read_text()
    chain = __import__("edgar_warehouse.rules.files", fromlist=["files"]).combined(REPO / "rules" / "load-jobs.yaml")
    assert not sorted(s["name"] for s in chain["subpipelines"] if f'"{s["name"]}"' in text)


def test_each_load_gets_its_own_activity_so_no_poller_of_an_older_worker_takes_its_tasks():
    """Measured: a long poll still held by the worker compose had just replaced took the readiness task 3 ms after it was
    scheduled; that poller was gone, so the task never ran and timed out on its heartbeat. A new activity per load is polled
    only by the worker started with it; the older activities are deleted."""
    import re

    script = (MACHINE.parent / "load.sh").read_text()
    (name,) = re.findall(r"create-activity --name (\S+)", script)
    assert "$" in name, name
    assert "delete-activity" in script
    assert script.index("delete-activity") < script.index("create-activity") < script.index('up -d worker')


def test_a_poll_that_fails_costs_the_poller_a_moment_never_its_slot(monkeypatch):
    class Flaky(Client):
        def get_activity_task(self, activityArn, workerName):
            if not getattr(self, "failed", False):
                self.failed = True
                raise ConnectionError("the emulator restarted")
            return super().get_activity_task(activityArn, workerName)
    monkeypatch.setattr(activity_worker.time, "sleep", lambda s: None)
    client = Flaky([{"action": "step", "step": "company"}])
    activity_worker.work(client, "arn", lambda argv: Process(0), tasks=1)
    assert client.reports[0][0] == "success"


def test_a_plan_of_every_lane_checks_the_waits_and_marks_no_load_start():
    started = []
    client = Client([{"action": "lanes", "plan": True}])
    activity_worker.work(client, "arn", lambda argv: started.append(argv[2:]) or Process(0), tasks=1)
    assert started == [["--begin", "--plan"]] and client.reports[0][0] == "success"


def test_named_steps_are_checked_in_their_order_before_the_first_runs_and_a_refusal_stops_the_load():
    """Measured: six named steps loaded, then the seventh waited on a step not in the run. The check runs first."""
    started = []
    client = Client([{"action": "begin", "steps": ["a1", "b1"], "plan": False}, {"action": "lanes"}])
    activity_worker.work(client, "arn", lambda argv: started.append(argv[2:]) or Process(2), tasks=2)
    assert started == [["--begin", "--steps", "a1,b1"], ["--begin"]]
    assert [r[0] for r in client.reports] == ["failure", "failure"]
    states = json.loads(MACHINE.read_text())["States"]
    begin = states["Begin"]
    assert begin["Parameters"] == {"action": "begin", "steps.$": "$.steps", "plan.$": "$.plan", "force.$": "$.force", "files.$": "$.files"} and begin["Next"] == "Start"
    assert "Catch" not in begin and "Retry" not in begin  # a refusal ends the execution before any step


def test_a_lane_that_ends_without_success_has_the_step_it_held_recorded():
    started = []
    codes = iter([Process(-9), Process(0)])
    client = Client([{"action": "lane", "lane": "1"}])
    activity_worker.work(client, "arn", lambda argv: started.append(argv[2:]) or next(codes), tasks=1)
    assert started == [["--lane", "1"], ["--lane", "1", "--mark-stopped"]]
    assert client.reports == [("failure", "t0", "Exit-9")]


def test_the_worker_runs_under_an_init_that_reaps_its_exited_children():
    """Measured on the loader image: with the activity worker as PID 1, 20 orphaned children that exited stayed as 20
    zombies; under Docker's init (`init: true`, `docker-init` as PID 1) none stayed. A move or a stop leaves such orphans."""
    worker = yaml.safe_load((MACHINE.parent / "compose.yml").read_text())["services"]["worker"]
    assert worker["init"] is True


def test_the_exporter_runs_in_the_pipeline_from_the_same_image_and_sees_the_workers_processes():
    """Measured: the exporter served from a deleted checkout reported `load_monitor_up 0`, and a host `ps` cannot see a load
    that runs in a container; so the exporter shares the worker's process space and mounts only what it reads."""
    compose = yaml.safe_load((MACHINE.parent / "compose.yml").read_text())["services"]
    exporter, worker = compose["exporter"], compose["worker"]
    assert exporter["image"] == worker["image"] and exporter["pid"] == "service:worker"
    assert exporter["entrypoint"][1].endswith("load-monitoring/scripts/exporter.py") and exporter["entrypoint"][-1] == "serve"
    assert exporter["volumes"] == ["${STORES}:${STORES}:ro", "${LOGS}:${LOGS}:ro"]  # never the logins folder: it holds other private files
    assert exporter["depends_on"]["worker"]["restart"] is True
    assert "up -d worker exporter" in (MACHINE.parent / "load.sh").read_text()


@pytest.mark.parametrize("task, forced", [
    ({"action": "step", "step": "company", "plan": False, "force": True}, True),
    ({"action": "lane", "lane": "1", "plan": False, "force": True}, True),
    ({"action": "step", "step": "company", "plan": False, "force": False}, False),
    ({"action": "step", "step": "company", "plan": False}, False),
    ({"action": "step", "step": "company", "plan": True, "force": True}, False)])
def test_a_forced_task_runs_its_load_with_force_publish_and_a_plan_never_does(task, forced):
    assert ("--force" in activity_worker.command(task)) is forced


def test_every_task_that_carries_the_plan_carries_the_force_the_execution_started_with():
    machine = json.loads(MACHINE.read_text())

    def walk(node):
        if isinstance(node, dict):
            if "plan.$" in node:
                yield node
            for value in node.values():
                yield from walk(value)
        elif isinstance(node, list):
            for value in node:
                yield from walk(value)
    carriers = list(walk(machine))
    assert len(carriers) >= 6 and all(c.get("force.$") == "$.force" for c in carriers)
    assert all(c.get("files.$") == "$.files" for c in carriers)  # and the named files, if any


@pytest.mark.parametrize("task", [{"action": "step", "step": "a", "plan": False}, {"action": "lane", "lane": "1", "plan": False}])
def test_a_task_given_files_loads_only_those_and_one_given_none_names_none(task):
    command = activity_worker.command({**task, "files": ["1.json", "2.json"]})
    assert command[command.index("--documents") + 1] == "1.json,2.json"
    assert "--documents" not in activity_worker.command({**task, "files": []}) and "--documents" not in activity_worker.command(task)


@pytest.mark.parametrize("files", [["a,b"], [""], "1.json", [1]])
def test_a_task_with_files_of_another_shape_is_refused(files):
    with pytest.raises(ValueError):
        activity_worker.command({"action": "lane", "lane": "1", "files": files})


@pytest.mark.parametrize("task", [
    {"action": "lanes", "files": ["1.json"]}, {"action": "lanes", "steps": ["a", "b"], "files": ["1.json"]},
    {"action": "lanes", "steps": ["a"], "plan": True, "files": ["1.json"]}, {"action": "lanes", "steps": ["a"], "files": ["-x"]}])
def test_files_go_with_exactly_one_step_and_no_plan_or_the_load_starts_nothing(task):
    """The load's first task: files with no step would be asked of every subpipeline."""
    client, started = Client([]), []
    assert activity_worker.run_task(client, "token", task, start=started.append) == -1
    assert started == [] and client.reports == [("failure", "token", "BadInput")]



def test_a_load_that_outlasts_its_window_reports_the_miss_and_goes_on():
    """Operator, 2026-11-24: "do not stop at 2 hours but report the miss": the window is 2 hours, and nothing stops the execution."""
    script = (MACHINE.parent / "load.sh").read_text()
    assert "LOAD_DEADLINE_HOURS:-2" in script and "DEADLINE MISSED" in script
    assert "stop-execution" not in script


def test_the_worker_mounts_the_folder_of_the_run_documents_that_worker_env_names():
    """A run driven again reads its frozen rules from the manifest root; with that folder not mounted, the worker saw the file
    as missing and reported a corrupt control document."""
    compose = yaml.safe_load((MACHINE.parent / "compose.yml").read_text())
    mounts = [v for v in compose["services"]["worker"]["volumes"] if "MANIFESTS" in v]
    assert len(mounts) == 1 and mounts[0].endswith(":${MANIFESTS}") and not mounts[0].endswith(":ro")
    script = (MACHINE.parent / "load.sh").read_text()
    assert "BOOKKEEPING_MANIFEST_ROOT" in script and 'export MANIFESTS' in script


def test_one_load_at_a_time_is_the_state_machines_own_record_and_load_sh_keeps_no_lock_file():
    """A lock file left by a dead run refused the next start twice (operator, 2026-11-24: "There should be no application triggered
    lock"); Step Functions already says whether an execution is running."""
    script = (MACHINE.parent / "load.sh").read_text()
    assert "mkdir \"$lock\"" not in script and ".lock" not in script and "rmdir" not in script
    assert "--status-filter RUNNING" in script and "one load at a time" in script


def next_state(choice_state, given):
    """The state a Choice picks for `given`, evaluating the rules Step Functions supports here (And, IsPresent, BooleanEquals)."""
    def holds(rule):
        if "And" in rule:
            return all(holds(one) for one in rule["And"])
        name = rule["Variable"].removeprefix("$.")
        if "IsPresent" in rule:
            return (name in given) == rule["IsPresent"]
        return name in given and given[name] == rule["BooleanEquals"]
    return next((rule["Next"] for rule in choice_state["Choices"] if holds(rule)), choice_state["Default"])


def test_named_steps_run_in_their_lanes_at_once_unless_told_to_run_in_order_and_a_restart_repeats_nothing_done():
    """A forced load ignores the Change Journal, so a restart that runs every step repeats them all (it did: 13 minutes for one job).
    Named steps are taken by the lanes at once, as a load does; a run that named them with no `inlanes` ran them one after another
    for the hour it took (2026-12-07)."""
    states = json.loads(MACHINE.read_text())["States"]
    named = {"steps": ["a1", "b1"], "plan": False}
    assert next_state(states["Mode"], named) == "Lanes named"
    assert next_state(states["Mode"], {**named, "inlanes": True}) == "Lanes named"
    assert next_state(states["Mode"], {**named, "inlanes": False}) == "Begin"
    assert states["Lanes named"]["Parameters"] == {"action": "lanes", "steps.$": "$.steps", "plan.$": "$.plan", "force.$": "$.force", "files.$": "$.files"}
    assert states["Lanes named"]["Next"] == "Run lanes" and states["Lanes named"]["ResultPath"] == states["Lanes"]["ResultPath"]
    assert "--in-lanes" not in (MACHINE.parent / "load.sh").read_text()
    client = Client([{"action": "lanes", "steps": ["a1", "b1"], "plan": False}])
    started = []
    activity_worker.work(client, "arn", lambda argv: started.append(argv[2:]) or Process(0), tasks=1)
    assert started == [["--begin", "--steps", "a1,b1"]]  # the begin records the named steps, so each lane skips what is not named


def test_after_a_load_the_mirror_is_refreshed_a_plan_never_does_and_a_failed_refresh_leaves_the_load_done():
    states = json.loads(MACHINE.read_text())["States"]
    assert states["Mirror?"]["Choices"] == [{"Variable": "$.plan", "BooleanEquals": True, "Next": "Done"}]
    assert states["Mirror?"]["Default"] == "Refresh the mirror" and "plan.$" in states["Count"]["Parameters"]
    refresh = states["Refresh the mirror"]
    assert refresh["Next"] == "Done" and refresh["Catch"] == [{"ErrorEquals": ["States.ALL"], "ResultPath": None, "Next": "Done"}]
    started = []
    client = Client([refresh["Parameters"]])
    activity_worker.work(client, "arn", lambda argv: started.append(Path(argv[1])) or Process(0), tasks=1)
    assert [path.name for path in started] == ["mirror_refresh.py"] and started[0].is_file()


RUN_MACHINE = MACHINE.parent / "aws-run.asl.json"


def after(state: dict) -> list[str]:
    """Every state the given one can go to."""
    named = [state.get("Next"), state.get("Default")]
    named += [way.get("Next") for way in [*state.get("Choices", []), *state.get("Catch", [])]]
    return [name for name in named if name]


def test_once_the_aws_load_task_is_started_no_way_ends_the_load_without_stopping_it():
    """The task is billed while it runs, and nothing outside AWS stops it."""
    states = json.loads(RUN_MACHINE.read_text())["States"]
    stops = {name for name, s in states.items() if s.get("Resource", "").endswith(":ecs:stopTask")}
    seen, todo = set(), after(states["Start the task"])
    while todo:
        name = todo.pop()
        if name in seen or name in stops:
            continue
        seen.add(name)
        assert states[name]["Type"] not in ("Succeed", "Fail") and not states[name].get("End"), name
        todo += after(states[name])
    assert stops and {"Load", "Look at the task"} <= seen
    for name in ("Load", "Look at the task"):  # a failure of the load, or of looking at the task, stops it too
        assert states[name]["Catch"][0]["ErrorEquals"] == ["States.ALL"] and states[name]["Catch"][0]["Next"] in stops


COMPARE = {"BooleanEquals": lambda a, b: a is b, "StringEquals": lambda a, b: a == b, "NumericGreaterThan": lambda a, b: a > b}


def holds(rule: dict, data: dict) -> bool:
    """One Choice rule as Step Functions reads it, for the operators the run machine uses. A path that is not there is an
    error unless the rule asks `IsPresent`. The next state each test below expects is the one AWS TestState answered for
    that state and input (the execution's input given in the state's input, since TestState takes no context there)."""
    if "And" in rule:
        return all(holds(each, data) for each in rule["And"])
    value, present = data, True
    for part in rule["Variable"].removeprefix("$$.").removeprefix("$.").replace("[0]", ".0").split("."):
        try:
            value = value[int(part)] if part == "0" else value[part]
        except (KeyError, IndexError):
            present = False
            break
    if "IsPresent" in rule:
        return present is rule["IsPresent"]
    assert present, f"States.Runtime: {rule['Variable']} is not there"
    ((operator, expected),) = [(key, value_) for key, value_ in rule.items() if key in COMPARE]
    return COMPARE[operator](value, expected)


def goes_to(name: str, data: dict) -> str:
    state = json.loads(RUN_MACHINE.read_text())["States"][name]
    return next((way["Next"] for way in state["Choices"] if holds(way, data)), state["Default"])


def test_the_aws_run_refuses_a_second_load_whether_its_execution_or_only_its_task_still_runs():
    assert goes_to("Another load?", {"running": {"count": 1}}) == "Running load executions"  # this execution is the one running
    assert goes_to("Another load?", {"running": {"count": 2}}) == "A load is running"
    assert goes_to("A load execution already?", {"inner": {"count": 0}}) == "Load tasks"
    assert goes_to("A load execution already?", {"inner": {"count": 1}}) == "A load is running"
    assert goes_to("A load task already?", {"tasks": {"count": 0}}) == "What is loaded?"
    assert goes_to("A load task already?", {"tasks": {"count": 1}}) == "A load is running"


@pytest.mark.parametrize(("given", "defaults"), [
    ({}, "Defaults of a whole load"), ({"force": True}, "Defaults of a whole load"), ({"plan": False}, "Defaults of a whole load"),
    ({"plan": True}, "Defaults of a part"), ({"steps": ["a1"]}, "Defaults of a part")])
def test_a_whole_aws_load_finishes_and_a_plan_or_named_steps_do_not(given, defaults):
    assert goes_to("What is loaded?", {"Execution": {"Input": given}}) == defaults
    states = json.loads(RUN_MACHINE.read_text())["States"]
    assert states[defaults]["Parameters"]["finish"] is (defaults == "Defaults of a whole load")
    assert states[defaults]["Parameters"]["files"] == []  # every task reads `$.files`, so each load states it


def test_the_aws_run_refuses_a_plan_with_a_finish_before_it_starts_a_task():
    assert goes_to("Plan or finish?", {"load": {"plan": True, "finish": True}}) == "A plan has no finish"
    for plan, finish in ((True, False), (False, True), (False, False)):
        assert goes_to("Plan or finish?", {"load": {"plan": plan, "finish": finish}}) == "Start the task"


def test_the_load_starts_once_the_worker_runs_and_a_task_not_yet_listed_is_waited_for():
    assert goes_to("Is the worker running?", {"seen": {"task": [], "worker": []}}) == "Wait for the task"
    assert goes_to("Is the worker running?", {"seen": {"task": ["PENDING"], "worker": ["PENDING"]}}) == "Wait for the task"
    assert goes_to("Is the worker running?", {"seen": {"task": ["RUNNING"], "worker": ["RUNNING"]}}) == "Load"
    assert goes_to("Is the worker running?", {"seen": {"task": ["STOPPED"], "worker": ["STOPPED"]}}) == "Stop the failed load's task"


def run_label(tmp_path, *, run=None, day="20261129"):
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "LOGS": str(tmp_path), "RUN_LABEL_DATE": day}
    if run:
        env["RUN"] = run
    script = Path(__file__).resolve().parents[2] / "infra/load-pipeline/run-label.sh"
    return subprocess.run(["bash", str(script)], env=env, capture_output=True, text=True, check=True).stdout.strip()


def test_publishing_captures_checks_each_folder_and_copies_only_where_the_bucket_lacks_a_file(tmp_path):
    """A stand-in `aws`: a dry run lists a file only for the folder the bucket does not hold in full."""
    calls = tmp_path / "calls"
    (tmp_path / "aws").write_text(f'''#!/bin/sh
echo "$@" >> "{calls}"
case "$1 $2" in
  "sts get-caller-identity") echo 690839588395 ;;
  "s3 sync") case "$*" in *--dryrun*) case "$*" in *invented/short*) echo "(dryrun) upload: one" ;; esac ;; esac ;;
esac
''')
    (tmp_path / "uv").write_text("#!/bin/sh\nprintf 'invented/held\\ninvented/short\\n'\n")
    for name in ("aws", "uv"):
        (tmp_path / name).chmod(0o755)
    env = {"PATH": f"{tmp_path}:/usr/bin:/bin", "HOME": str(tmp_path), "DATA_HOME": str(tmp_path / "data")}
    done = subprocess.run(["bash", str(MACHINE.parent / "aws-publish.sh"), "captures"], env=env, capture_output=True, text=True, check=True)
    copied = [line for line in calls.read_text().splitlines() if line.startswith("s3 sync") and "--dryrun" not in line]
    assert all("captures/invented/short" in line and "--size-only" in line for line in copied)
    # A folder is complete once the bucket holds its receipts, so they are copied after every file they name.
    assert ["--exclude receipts.jsonl" in line for line in copied] == [True, False]
    assert "invented/held: the bucket holds it" in done.stdout and "invented/short: copying 1 files" in done.stdout


def test_a_load_without_a_run_label_gets_a_fresh_one_no_earlier_load_used(tmp_path):
    assert run_label(tmp_path) == "local-20261129"
    (tmp_path / "chain-local-20261129.log").write_text("")
    assert run_label(tmp_path) == "local-20261129-2"
    (tmp_path / "chain-local-20261129-2.log").write_text("")
    assert run_label(tmp_path) == "local-20261129-3"
    assert run_label(tmp_path, day="20261130") == "local-20261130"


def test_a_load_with_a_run_label_resumes_that_load(tmp_path):
    (tmp_path / "chain-local-20261129.log").write_text("")
    assert run_label(tmp_path, run="local-20261129") == "local-20261129"


def test_a_lane_the_execution_gave_up_on_records_the_step_it_held():
    class Gone(Process):
        def __init__(self):
            super().__init__(-15)
            self.waits = 0

        def wait(self, timeout=None):
            if timeout is not None:
                raise activity_worker.subprocess.TimeoutExpired("lane", timeout)
            return -15

        def terminate(self):
            pass
    client = Client([])

    class TaskTimedOut(Exception):
        pass
    client.exceptions = type("E", (), {"TaskTimedOut": TaskTimedOut})

    def heartbeat(taskToken):
        raise TaskTimedOut()
    client.send_task_heartbeat = heartbeat
    started = []
    activity_worker.run_task(client, "t", {"action": "lane", "lane": "3"},
                             lambda argv: started.append(argv[2:]) or (Gone() if len(started) == 1 else Process(0)), every=0.01)
    assert started == [["--lane", "3"], ["--lane", "3", "--mark-stopped"]]


def test_the_worker_names_as_many_lanes_as_the_limits_state(tmp_path, monkeypatch):
    limits = tmp_path / "limits.json"
    limits.write_text('{"lanes": 5}')
    monkeypatch.setenv("LOAD_LIMITS", str(limits))
    assert activity_worker.lanes() == ["1", "2", "3", "4", "5"]
