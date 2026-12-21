"""Each model call the gateway passes is kept as one line of counts, never its text; `usage` sums them by model and ET hour or day.
Invented values only."""
import argparse
import importlib
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).parents[2] / "skills/model-gateway/scripts"
sys.path.insert(0, str(SCRIPTS))
gateway = importlib.import_module("gateway")

AT = 1797865800.0  # 2026-12-21 15:10 UTC, 10:10 ET


def payload(status="success", code=None, at=AT, model="openai/gpt-6-luna", tokens=(1000, 200)):
    return {"status": status, "model_group": model, "model": model.replace("openai/", ""), "startTime": at, "endTime": at + 4.5,
            "prompt_tokens": tokens[0], "completion_tokens": tokens[1], "messages": [{"role": "user", "content": "Northwind holds ZZZZZZ104"}],
            "response": {"content": "Northwind"}, "error_str": "key sk-invented in the url",
            "error_information": {"error_code": code, "error_message": "Northwind"} if code else None, "response_cost": 0.0,
            "model_map_information": {"model_map_key": model, "model_map_value": {"max_input_tokens": 10000}}}


PRICES = {"gpt-6-luna": {"input_cost_per_token": 1e-07, "output_cost_per_token": 5e-07}}  # invented API prices of the same model


def test_a_kept_call_holds_its_counts_and_no_text():
    row = gateway.usage_row(payload(), PRICES)
    assert row == {"at": "2026-12-21T15:10:00+00:00", "model": "openai/gpt-6-luna", "served_by": "gpt-6-luna", "status": "ok",
                   "tokens_in": 1000, "tokens_out": 200, "seconds": 4.5, "cost": 0.0, "api_cost": 0.0002, "context_max": 10000}
    assert "Northwind" not in json.dumps(gateway.usage_row(payload("failure", "429"), PRICES))


def test_a_model_with_no_api_price_has_no_api_cost():
    assert gateway.usage_row(payload(model="openai/gpt-6.2-sol"), PRICES)["api_cost"] is None


def test_a_refusal_for_the_limit_is_told_apart_from_another_failure():
    assert gateway.usage_row(payload("failure", "429"), PRICES)["status"] == "refused"
    assert gateway.usage_row(payload("failure", "500"), PRICES)["status"] == "failed 500"


def test_usage_sums_each_model_by_et_hour(tmp_path, capsys, monkeypatch):
    kept = tmp_path / "usage.jsonl"
    rows = [payload(), payload(at=AT + 2400, tokens=(500, 100)), payload("failure", "429", model="openai/gpt-6.2-sol"),
            payload(at=AT + 3600)]  # 11:10 ET
    rows[1]["endTime"] = rows[1]["startTime"] + 9
    kept.write_text("".join(json.dumps(gateway.usage_row(row, PRICES)) + "\n" for row in rows))
    monkeypatch.setattr(gateway, "USAGE", kept)
    gateway.usage(argparse.Namespace(since="2026-12-21", by="hour"))
    lines = capsys.readouterr().out.splitlines()
    assert ("2026-12-21 10:00  openai/gpt-6-luna    calls 2  ok 2  refused 0  failed 0  tokens in 1500  out 300  cost $0.0000  "
            "at API price $0.0003  seconds median 6.75 slowest 9.0  largest context 10.0%") in lines
    assert ("2026-12-21 10:00  openai/gpt-6.2-sol   calls 1  ok 0  refused 1  failed 0  tokens in 1000  out 200  cost $0.0000  "
            "at API price n/a  seconds median 4.5 slowest 4.5  largest context 10.0%") in lines
    assert any(line.startswith("2026-12-21 11:00  openai/gpt-6-luna    calls 1") for line in lines)


def test_usage_counts_from_the_day_it_is_given(tmp_path, capsys, monkeypatch):
    kept = tmp_path / "usage.jsonl"
    kept.write_text("".join(json.dumps(gateway.usage_row(payload(at=at), PRICES)) + "\n" for at in (AT - 86400, AT)))
    monkeypatch.setattr(gateway, "USAGE", kept)
    gateway.usage(argparse.Namespace(since="2026-12-21", by="day"))
    assert capsys.readouterr().out.splitlines()[0].startswith("2026-12-21  openai/gpt-6-luna    calls 1 ")


def test_the_gateway_keeps_every_call_and_asks_no_limit_refusal_again(tmp_path, monkeypatch):
    monkeypatch.setattr(gateway, "HOME", tmp_path)
    monkeypatch.setattr(gateway, "ENV", tmp_path / "gateway.env")
    monkeypatch.setattr(gateway, "CONFIG", tmp_path / "litellm.yaml")
    gateway.init(argparse.Namespace(role=[("REASONING", "chatgpt/gpt-6-luna")], app_env=None, endpoint=""))
    config = json.loads((tmp_path / "litellm.yaml").read_text())
    assert config["litellm_settings"]["callbacks"] == ["usage_record.record"]
    assert config["router_settings"]["retry_policy"]["RateLimitErrorRetries"] == 0
