"""The model gateway acts only on the process it started, passes only a structured answer that is the schema, and reads a
quoted setting as a shell does; invented values only."""
import importlib.util
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[2] / "skills/model-gateway/scripts/gateway.py"
spec = importlib.util.spec_from_file_location("gateway", SCRIPT)
gateway = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gateway)


ME = os.getuid()

DRIVER = """
import importlib.util, sys
spec = importlib.util.spec_from_file_location("gateway", sys.argv[1])
gateway = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gateway)
sys.executable = sys.argv[2]
gateway.listeners = lambda: []
gateway.up(None)
"""


@pytest.mark.parametrize("stop", [signal.SIGINT, signal.SIGTERM])
def test_an_up_stopped_before_it_records_the_gateway_leaves_nothing_running(tmp_path, stop):
    """A stand-in gateway that never answers; `up` is stopped while it waits, and the stand-in must stop with it."""
    started = tmp_path / "started"
    (tmp_path / "bin").mkdir()
    litellm = tmp_path / "bin" / "litellm"
    litellm.write_text(f"#!/bin/sh\necho $$ > '{started}'\nexec sleep 120\n")
    litellm.chmod(0o755)
    up = subprocess.Popen([sys.executable, "-c", DRIVER, str(SCRIPT), str(tmp_path / "bin" / "python")],
                          env=os.environ | {"GATEWAY_DIR": str(tmp_path)}, stderr=subprocess.DEVNULL)
    deadline = time.monotonic() + 20
    while not (started.exists() and started.read_text().strip()) and time.monotonic() < deadline:
        time.sleep(0.05)
    standin = int(started.read_text())
    up.send_signal(stop)
    up.wait(timeout=40)
    try:
        os.kill(standin, 0)
    except ProcessLookupError:
        return
    os.kill(standin, signal.SIGKILL)
    raise AssertionError(f"the stand-in gateway was left running after {stop.name}")


def test_the_process_up_started_is_the_gateway_while_it_listens():
    assert gateway.owned(4101, [4101], ME)


def test_another_service_on_the_port_is_not_the_gateway_whatever_it_runs():
    assert not gateway.owned(4101, [5202], ME)


def test_a_listener_of_another_user_is_not_the_gateway():
    assert not gateway.owned(4101, [4101], ME + 1)


def test_with_no_recorded_process_no_listener_is_the_gateway():
    assert not gateway.owned(None, [4101], ME)


def test_the_recorded_process_is_found_beside_another_listener_on_the_port():
    assert gateway.owned(4101, [5202, 4101], ME)


def test_a_folder_with_a_space_records_and_reads_the_process(tmp_path, monkeypatch):
    monkeypatch.setattr(gateway, "PID", tmp_path / "model gateway" / "gateway.pid")
    gateway.PID.parent.mkdir()
    gateway.write_private(gateway.PID, "4101\n")
    assert gateway.recorded() == 4101


def test_an_answer_given_as_parts_is_reported_not_raised():
    assert gateway.judge([{"type": "text", "text": "ok"}], True) == "not text"


def test_a_structured_answer_with_a_field_outside_the_schema_fails():
    assert gateway.judge('{"answer": "ok", "extra": 1}', True) == "not the schema"


def test_a_structured_answer_that_is_not_text_fails():
    assert gateway.judge('{"answer": 1}', True) == "empty answer"


def test_a_structured_answer_that_is_the_schema_passes():
    assert gateway.judge('{"answer": "ok"}', True) == "ok"


def test_a_quoted_setting_reads_without_its_quotes(tmp_path):
    env = tmp_path / "gateway.env"
    env.write_text("OPENAI_API_KEY=\"sk-invented\"\nANTHROPIC_API_KEY='sk-other'\nLITELLM_MASTER_KEY=sk-bare\n")
    assert gateway.read_env(env) == {"OPENAI_API_KEY": "sk-invented", "ANTHROPIC_API_KEY": "sk-other",
                                     "LITELLM_MASTER_KEY": "sk-bare"}
