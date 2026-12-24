"""The model gateway and the local embedding model act only on the process they started; the gateway passes only a structured
answer that is the schema; the embedding settings go into an app's env file and come back out; invented values only."""
import argparse
import hashlib
import http.server
import importlib
import json
import os
import signal
import subprocess
import sys
import threading
from types import SimpleNamespace
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).parents[2] / "skills/model-gateway/scripts"
sys.path.insert(0, str(SCRIPTS))
gateway, embedding, local_service = (importlib.import_module(name) for name in ("gateway", "embedding", "local_service"))


ME = os.getuid()

DRIVER = """
import sys
sys.path.insert(0, sys.argv[1])
import gateway, local_service
sys.executable = sys.argv[2]
local_service.listeners = lambda port: []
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
    up = subprocess.Popen([sys.executable, "-c", DRIVER, str(SCRIPTS), str(tmp_path / "bin" / "python")],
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


@pytest.mark.parametrize("stop", [signal.SIGINT, signal.SIGTERM])
def test_a_stop_that_lands_while_the_process_starts_stops_it(tmp_path, monkeypatch, stop):
    """The stop signal arrives after the process exists but before `up` holds it; the process must stop with `up`."""
    started = []
    real = subprocess.Popen

    def popen_then_stopped(*args, **kwargs):
        process = real(["sleep", "120"], start_new_session=True)
        started.append(process)
        os.kill(os.getpid(), stop)
        time.sleep(0.2)
        return process

    monkeypatch.setattr(local_service.subprocess, "Popen", popen_then_stopped)
    monkeypatch.setattr(local_service, "listeners", lambda port: [])
    service = local_service.Service("stand-in", 4999, "/health", tmp_path / "log", tmp_path / "pid")
    try:
        with pytest.raises((SystemExit, KeyboardInterrupt)):
            service.up(["unused"], {})
        assert started[0].poll() is not None, f"the stand-in was left running after {stop.name}"
    finally:
        if started and started[0].poll() is None:
            started[0].kill()
            started[0].wait()


@pytest.mark.parametrize("stop", [signal.SIGINT, signal.SIGTERM])
def test_a_stop_that_lands_while_the_process_is_recorded_stops_it(tmp_path, monkeypatch, stop):
    """The process serves, and the stop arrives while `up` records it: `up` must not report it up, and nothing is left."""
    process = subprocess.Popen(["sleep", "120"], start_new_session=True)
    real = local_service.write_private

    def recorded_then_stopped(path, text):
        real(path, text)
        os.kill(os.getpid(), stop)

    monkeypatch.setattr(local_service.subprocess, "Popen", lambda *args, **kwargs: process)
    monkeypatch.setattr(local_service.Service, "wait", lambda self, started, stops: None)
    monkeypatch.setattr(local_service, "write_private", recorded_then_stopped)
    monkeypatch.setattr(local_service, "listeners", lambda port: [])
    service = local_service.Service("stand-in", 4999, "/health", tmp_path / "log", tmp_path / "pid")
    try:
        with pytest.raises(SystemExit):
            service.up(["unused"], {})
        assert process.poll() is not None and not service.pid.exists(), f"the stand-in was left after {stop.name}"
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()

def test_the_process_up_started_is_the_gateway_while_it_listens():
    assert local_service.owned(4101, [4101], ME)


def test_another_service_on_the_port_is_not_the_gateway_whatever_it_runs():
    assert not local_service.owned(4101, [5202], ME)


def test_a_listener_of_another_user_is_not_the_gateway():
    assert not local_service.owned(4101, [4101], ME + 1)


def test_with_no_recorded_process_no_listener_is_the_gateway():
    assert not local_service.owned(None, [4101], ME)


def test_the_recorded_process_is_found_beside_another_listener_on_the_port():
    assert local_service.owned(4101, [5202, 4101], ME)


def test_a_folder_with_a_space_records_and_reads_the_process(tmp_path):
    pid = tmp_path / "model gateway" / "gateway.pid"
    pid.parent.mkdir()
    local_service.write_private(pid, "4101\n")
    assert local_service.Service("gateway", 4000, "/", tmp_path / "log", pid).recorded() == 4101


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
    assert local_service.read_env(env) == {"OPENAI_API_KEY": "sk-invented", "ANTHROPIC_API_KEY": "sk-other",
                                     "LITELLM_MASTER_KEY": "sk-bare"}


@pytest.fixture
def app(tmp_path, monkeypatch):
    """An app's env file on a hosted embedding model, and the local service's own key."""
    monkeypatch.setattr(embedding, "KEY", tmp_path / "embedding.env")
    monkeypatch.setattr(embedding, "HOME", tmp_path / "home")
    embedding.HOME.mkdir()
    embedding.KEY.write_text("LLAMA_API_KEY=local-invented\n")
    env = tmp_path / "app.env"
    env.write_text("# models\nEMBED_ENDPOINT=https://hosted.invalid/v1\nEMBED_API_KEY=hosted-invented\nAPP_URL=http://127.0.0.1:3000\n")
    return env


def wire(app):
    embedding.wire(argparse.Namespace(app_env=str(app), endpoint="http://host.invalid:4001/v1"))


def test_wiring_sets_the_app_to_the_local_model_under_the_name_that_makes_it_write_its_prefixes(app):
    wire(app)
    assert local_service.read_env(app) == {
        "EMBED_ENDPOINT": "http://host.invalid:4001/v1", "EMBED_API_KEY": "local-invented",
        "EMBED_MODEL": "nemotron-3.5-embed-1b-nvfp4", "APP_URL": "http://127.0.0.1:3000"}


def test_wiring_twice_then_unwiring_puts_the_hosted_settings_back(app):
    wire(app)
    wire(app)
    embedding.unwire(argparse.Namespace(app_env=str(app)))
    assert local_service.read_env(app) == {"EMBED_ENDPOINT": "https://hosted.invalid/v1", "EMBED_API_KEY": "hosted-invented",
                                           "EMBED_MODEL": "", "APP_URL": "http://127.0.0.1:3000"}


def test_the_kept_settings_are_readable_by_their_owner_alone(app):
    wire(app)
    assert embedding.replaced(app).stat().st_mode & 0o777 == 0o600


GOOD = {"model": "nemotron-3.5-embed-1b-nvfp4", "dimensions": 2048, "query_to_passage": 0.8, "stored": 32, "least_alike": 0.9998}


def test_a_container_whose_search_matches_what_it_holds_passes():
    assert embedding.judge(GOOD) == []


def test_a_container_that_holds_nothing_yet_passes():
    assert embedding.judge(GOOD | {"stored": 0, "least_alike": None}) == []


@pytest.mark.parametrize("bad", [{"model": "nvidia/nemotron-3.5-embed-1b"}, {"dimensions": 1536}, {"query_to_passage": 1.0},
                                 {"least_alike": 0.26}])
def test_a_container_on_another_model_size_prefix_or_vector_space_fails(bad):
    assert len(embedding.judge(GOOD | bad)) == 1


def test_a_download_that_is_not_the_recorded_file_is_not_kept(tmp_path):
    source, kept = tmp_path / "source", tmp_path / "kept"
    source.write_bytes(b"changed")
    with pytest.raises(SystemExit, match="does not match"):
        embedding.fetch(source.as_uri(), kept, hashlib.sha256(b"recorded").hexdigest())
    assert sorted(path.name for path in tmp_path.iterdir()) == ["source"]


def test_a_file_damaged_on_disk_is_replaced_by_the_recorded_one(tmp_path):
    source, kept = tmp_path / "source", tmp_path / "kept"
    source.write_bytes(b"recorded")
    kept.write_bytes(b"damaged")
    embedding.fetch(source.as_uri(), kept, hashlib.sha256(b"recorded").hexdigest())
    assert kept.read_bytes() == b"recorded"


def test_wiring_again_with_a_new_key_keeps_the_hosted_settings(app):
    wire(app)
    embedding.KEY.write_text("LLAMA_API_KEY=local-second\n")
    wire(app)
    assert local_service.read_env(embedding.replaced(app))["EMBED_API_KEY"] == "hosted-invented"
    assert local_service.read_env(app)["EMBED_API_KEY"] == "local-second"


def test_wiring_a_file_that_is_not_there_keeps_nothing_for_unwire(app):
    with pytest.raises(SystemExit, match="no such file"):
        wire(app.with_name("missing.env"))
    assert list(embedding.HOME.iterdir()) == []


def test_each_app_gets_its_own_settings_back(app):
    other = app.with_name("other.env")
    other.write_text("EMBED_ENDPOINT=https://other.invalid/v1\nEMBED_API_KEY=other-invented\nEMBED_MODEL=other\n")
    wire(app)
    wire(other)
    embedding.unwire(argparse.Namespace(app_env=str(other)))
    embedding.unwire(argparse.Namespace(app_env=str(app)))
    assert local_service.read_env(other)["EMBED_API_KEY"] == "other-invented"
    assert local_service.read_env(app)["EMBED_API_KEY"] == "hosted-invented"


def test_a_private_file_whose_writing_is_cut_short_is_not_there(tmp_path, monkeypatch):
    def cut_short(path, text):
        with path.open("w") as file:
            file.write(text[:4])
        raise OSError("disk full")
    monkeypatch.setattr(Path, "write_text", cut_short)
    with pytest.raises(OSError):
        local_service.write_private(tmp_path / "kept.env", "EMBED_API_KEY=hosted-invented\n")
    assert not (tmp_path / "kept.env").exists()


def test_a_container_that_does_not_answer_in_time_fails_and_the_next_is_still_checked(tmp_path, monkeypatch, capsys):
    docker = tmp_path / "docker"
    docker.write_text("#!/bin/sh\n[ $2 = stalled ] && exec sleep 30\necho 'RESULT {\"model\": \"nemotron-3.5-embed-1b-nvfp4\", "
                      "\"dimensions\": 2048, \"query_to_passage\": 0.8, \"stored\": 32, \"least_alike\": 0.9998}'\n")
    docker.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setattr(embedding, "CHECK_SECONDS", 1, raising=False)
    monkeypatch.setattr(local_service.Service, "running", lambda self: 1)
    monkeypatch.setattr(embedding, "host_answers", lambda: True)
    with pytest.raises(SystemExit) as ended:
        embedding.check(argparse.Namespace(container=["stalled", "working"]))
    lines = capsys.readouterr().out.splitlines()
    assert ended.value.code == 1
    assert lines[1:] == ["stalled: failed, no answer in 1 s", "working: a sample of 32 stored vectors, least alike 0.9998; ok", "FAIL"]


@pytest.mark.parametrize("longest, answers", [(4096, False), (8192, True)])
def test_a_service_that_refuses_a_wide_tables_text_does_not_pass(app, monkeypatch, longest, answers):
    class Model(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            text, = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["input"]
            self.send_response(200 if len(text.split()) <= longest else 500)
            self.end_headers()
            self.wfile.write(json.dumps({"data": [{"embedding": [0.0] * 2048}]}).encode())

        def log_message(self, *_):
            pass

    with http.server.HTTPServer(("127.0.0.1", 0), Model) as service:
        threading.Thread(target=service.serve_forever, daemon=True).start()
        monkeypatch.setattr(embedding, "PORT", service.server_port)
        assert embedding.host_answers() is answers
        service.shutdown()


def test_a_stalled_check_ends_by_itself_inside_the_container(tmp_path):
    for module, text in {"psycopg": "import time\ndef connect(_): time.sleep(30)\n", "auto_ontology/__init__": "", "auto_ontology/utils/__init__": "",
                         "auto_ontology/utils/embedding": "class get_embed_params: pass\ndef embed_texts(*_): return [[1.0]]\n",
                         "auto_ontology/utils/retriever": "class get_semantic_vdb: connection_string = ''\n"}.items():
        (tmp_path / module).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f"{module}.py").write_text(text)
    ended = subprocess.run([sys.executable, "-c", embedding.CONTAINER_CHECK, "1"], env={**os.environ, "PYTHONPATH": str(tmp_path)}, timeout=10)
    assert ended.returncode == -signal.SIGALRM


@pytest.mark.parametrize("pid, told", [(4321, True), (None, False)])
def test_a_model_written_while_the_gateway_runs_says_the_gateway_must_start_again(tmp_path, monkeypatch, capsys, pid, told):
    for name, value in {"HOME": tmp_path, "ENV": tmp_path / "gateway.env", "CONFIG": tmp_path / "config.yaml",
                        "GATEWAY": argparse.Namespace(running=lambda: pid)}.items():
        monkeypatch.setattr(gateway, name, value)
    gateway.init(argparse.Namespace(role=[("REASONING", "chatgpt/larger-model")], effort=None, app_env=None, endpoint=""))
    assert ("RESTART:" in capsys.readouterr().out) is told


@pytest.mark.parametrize("effort, told", [("high", {"reasoning_effort": "high"}), (None, {})])
def test_every_served_model_reasons_as_hard_as_init_was_told(tmp_path, monkeypatch, effort, told):
    for name, value in {"HOME": tmp_path, "ENV": tmp_path / "gateway.env", "CONFIG": tmp_path / "config.yaml",
                        "GATEWAY": argparse.Namespace(running=lambda: None)}.items():
        monkeypatch.setattr(gateway, name, value)
    roles = [("REASONING", "chatgpt/larger-model"), ("NON_REASONING", "chatgpt/smaller-model")]
    gateway.init(argparse.Namespace(role=roles, effort=effort, app_env=None, endpoint=""))
    models = json.loads((tmp_path / "config.yaml").read_text())["model_list"]
    assert [each["litellm_params"] for each in models] == [{"model": "chatgpt/larger-model"} | told, {"model": "chatgpt/smaller-model"} | told]


def test_a_claude_plan_model_is_served_by_the_signed_in_command_and_never_asked_twice(tmp_path, monkeypatch):
    for name in ("HOME", "ENV", "CONFIG"):
        monkeypatch.setattr(gateway, name, tmp_path / {"HOME": "", "ENV": "gateway.env", "CONFIG": "litellm.yaml"}[name])
    monkeypatch.setattr(gateway, "GATEWAY", SimpleNamespace(running=lambda: False))
    gateway.init(argparse.Namespace(role=[("REASONING", "claude-plan/claude-sonnet-5-6")], effort="medium", app_env=None, endpoint=None))
    config = json.loads((tmp_path / "litellm.yaml").read_text())
    [served] = config["model_list"]
    assert served["litellm_params"] == {"model": "claude-plan/claude-sonnet-5-6", "reasoning_effort": "medium", "num_retries": 0,
                                        "allowed_openai_params": ["reasoning_effort"]}
    assert config["litellm_settings"]["custom_provider_map"] == [
        {"provider": "claude-plan", "custom_handler": "claude_plan_handler.handler"}]
    assert "API_KEY" not in (tmp_path / "gateway.env").read_text().replace("MASTER_KEY", "")
