"""The model gateway acts only on its own listener, passes only a structured answer that is the schema, and reads a
quoted setting as a shell does; invented values only."""
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).parents[2] / "skills/model-gateway/scripts/gateway.py"
spec = importlib.util.spec_from_file_location("gateway", SCRIPT)
gateway = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gateway)


def test_the_listener_running_litellm_on_this_config_is_the_gateway():
    assert gateway.owns(f"/venv/bin/python /venv/bin/litellm --config {gateway.CONFIG} --host 127.0.0.1 --port 4000")


def test_another_service_on_the_port_is_not_the_gateway():
    assert not gateway.owns("/usr/local/bin/node dev-server.js --port 4000")


def test_a_litellm_on_another_config_is_not_this_gateway():
    assert not gateway.owns("/venv/bin/litellm --config /elsewhere/litellm.yaml --port 4000")


def test_a_litellm_on_a_file_beside_this_config_is_not_this_gateway():
    assert not gateway.owns(f"/venv/bin/litellm --config {gateway.CONFIG}.bak --port 4000")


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
