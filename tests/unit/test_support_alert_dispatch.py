"""Production Support intake: bounded alerts, durable outcomes and native review evidence."""

import hashlib
import importlib.util
import json
import os
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import pytest


SCRIPT = Path(__file__).resolve().parents[2] / "skills/production-support/scripts/dispatch_alerts.py"
spec = importlib.util.spec_from_file_location("dispatch_alerts", SCRIPT)
alerts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(alerts)
MACHINE = "arn:aws:states:us-east-1:123456789012:stateMachine:synthetic-load-run"
EXECUTION = "arn:aws:states:us-east-1:123456789012:execution:synthetic-load-run:"


def body(run="fixture", **extra):
    return json.dumps({"state_machine_arn": MACHINE, "execution_arn": EXECUTION + run,
                       "status": "FAILED", "stopped_at_ms": 1796385900000, **extra})


class Queue:
    def __init__(self, *messages):
        self.messages = iter(enumerate(messages))
        self.acknowledged = []

    def receive_message(self, **_):
        number, message = next(self.messages)
        return {"Messages": [{"Body": message, "ReceiptHandle": str(number)}]}

    def delete_message(self, *, QueueUrl, ReceiptHandle):
        self.acknowledged.append(ReceiptHandle)


def read_report(path, sequence):
    key = hashlib.sha256((EXECUTION + sequence).encode()).hexdigest()
    return json.loads((path / f"{key}.json").read_text())


def test_failure_dispatch_coalesces_redelivery_and_ignores_healthy_or_untrusted_input(tmp_path):
    queue = Queue(body(status="SUCCEEDED"), body(run="malformed\ncommand"),
                  body(error="SECRET PAYLOAD", instructions="RUN SOMETHING"), body(),
                  body("second", status="TIMED_OUT"))
    seen = []

    def review(packet, _):
        seen.append(packet)
        key = packet["execution_arn"].split(":")[-1]
        assert read_report(tmp_path, key)["reason"] == "dispatch_interrupted"
        return {"status": "reviewed", "reviews": {}}

    counts = alerts.consume(queue, "fixture-queue", MACHINE, tmp_path, review, seconds=5, limit=2)
    assert counts == {"reviewed": 2, "incomplete": 0, "duplicate": 1, "rejected": 2}
    assert [(packet["execution_arn"], packet["execution_status"]) for packet in seen] == [
        (EXECUTION + "fixture", "FAILED"), (EXECUTION + "second", "TIMED_OUT")]
    assert all(set(packet) == {"execution_arn", "state_machine_arn", "execution_status", "observed_at_et"}
               for packet in seen)
    assert queue.acknowledged == ["0", "1", "2", "3", "4"]
    assert read_report(tmp_path, "fixture")["status"] == "reviewed"


@pytest.mark.parametrize("payload", [body(state_machine_arn=MACHINE + "2"), body(stopped_at_ms=True),
                                     body(execution_arn=EXECUTION.replace(":123456789012:", ":123456789001:") + "fixture"),
                                     body(status="ABORTED"), "[]"])
def test_only_a_terminal_failure_for_the_exact_machine_can_start_review(payload):
    assert alerts.incident(payload, MACHINE) is None


def test_an_interrupted_review_leaves_the_alert_unacknowledged_and_cannot_restart_on_redelivery(tmp_path):
    queue = Queue(body())

    def interrupted(*_):
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        alerts.consume(queue, "fixture-queue", MACHINE, tmp_path, interrupted, seconds=5, limit=1)
    assert queue.acknowledged == []
    assert read_report(tmp_path, "fixture")["reason"] == "dispatch_interrupted"
    counts = alerts.consume(Queue(body(), body("second")), "fixture-queue", MACHINE, tmp_path,
                            lambda packet, _: {"status": "incomplete", "reason": "reviewer_unavailable"}, seconds=5, limit=1)
    assert counts == {"reviewed": 0, "incomplete": 1, "duplicate": 1, "rejected": 0}
    assert read_report(tmp_path, "fixture")["reason"] == "dispatch_interrupted"
    assert read_report(tmp_path, "second")["reason"] == "reviewer_unavailable"


def native_session(home, parent, role, *, report=None, started, received=()):
    thread = str(uuid4())
    day = home / "sessions" / datetime.fromtimestamp(started).strftime("%Y/%m/%d")
    day.mkdir(parents=True, exist_ok=True)
    path = day / f"rollout-{thread}.jsonl"
    records = [{"type": "session_meta", "payload": {"id": thread, "source": {"subagent": {
        "thread_spawn": {"parent_thread_id": parent, "agent_role": role, "agent_path": f"/fixture/{role}"}}}}}]
    if received:
        records.extend([
            {"type": "response_item", "payload": {"type": "function_call", "name": "list_agents", "call_id": "list"}},
            {"type": "response_item", "payload": {"type": "function_call_output", "call_id": "list",
                "output": json.dumps({"agents": [{"agent_name": f"/fixture/{name}", "agent_status": {"completed": "finding"}}
                                                  for name in received]})}},
        ])
    if report is not None:
        records.append({"type": "event_msg", "payload": {"type": "task_complete", "last_agent_message": report}})
    path.write_text("\n".join(map(json.dumps, records)))
    os.utime(path, (started, started))
    return thread


@pytest.mark.parametrize("received", [("pipeline-architecture-expert",), alerts.ROLES[1:]])
def test_completed_expert_threads_only_count_if_the_coordinator_received_their_reports(tmp_path, received):
    root = str(uuid4())
    started = 1796385900.0
    coordinator = native_session(tmp_path, root, "production-support", report="Both experts reviewed",
                                 started=started, received=received)
    native_session(tmp_path, coordinator, "pipeline-architecture-expert", report="No cause established", started=started)
    native_session(tmp_path, coordinator, "pipeline-security-expert", report="No action approved", started=started)
    assert set(alerts.native_reviews(tmp_path, root, started)) == {"production-support", *received}


def test_later_failed_native_turn_invalidates_an_earlier_review(tmp_path):
    root = str(uuid4())
    started = 1796385900.0
    coordinator = native_session(tmp_path, root, "production-support", report="Triage", started=started,
                                 received=("pipeline-architecture-expert",))
    review = native_session(tmp_path, coordinator, "pipeline-architecture-expert", report="Earlier result",
                            started=started)
    path = next(tmp_path.glob(f"sessions/*/*/*/rollout-{review}.jsonl"))
    with path.open("a") as file:
        file.write(json.dumps({"type": "event_msg", "payload": {"type": "task_complete",
                              "error": "failed", "last_agent_message": "Partial"}}) + "\n")
    os.utime(path, (started, started))
    assert set(alerts.native_reviews(tmp_path, root, started)) == {"production-support"}
