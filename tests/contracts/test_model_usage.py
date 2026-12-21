"""Each model call the gateway passes is kept as one line of counts, never its text; `usage` sums them by model and ET hour or day.
Invented values only."""
import argparse
import importlib
import json
import sys
import types
from datetime import date
from decimal import Decimal
from pathlib import Path

SCRIPTS = Path(__file__).parents[2] / "skills/model-gateway/scripts"
sys.path.insert(0, str(SCRIPTS))
gateway = importlib.import_module("gateway")

AT = 1797865800.0  # 2026-12-21 15:10 UTC, 10:10 ET


def payload(status="success", code=None, at=AT, model="openai/gpt-6-luna", tokens=(1000, 200), trace=None):
    return {"trace_id": trace or f"t{at}{model}{status}", "status": status, "model_group": model, "model": model.replace("openai/", ""), "startTime": at, "endTime": at + 4.5,
            "prompt_tokens": tokens[0], "completion_tokens": tokens[1], "messages": [{"role": "user", "content": "Northwind holds ZZZZZZ104"}],
            "response": {"content": "Northwind"}, "error_str": "key sk-invented in the url",
            "error_information": {"error_code": code, "error_message": "Northwind"} if code else None, "response_cost": 0.0,
            "model_map_information": {"model_map_key": model, "model_map_value": {"max_input_tokens": 10000}}}


PRICES = {"gpt-6-luna": {"input_cost_per_token": 1e-07, "output_cost_per_token": 5e-07}}  # invented API prices of the same model


def test_a_kept_call_holds_its_counts_and_no_text():
    row = gateway.usage_row(payload(), PRICES)
    assert row == {"at": "2026-12-21T15:10:00+00:00", "model": "openai/gpt-6-luna", "served_by": "gpt-6-luna", "status": "ok",
                   "tokens_in": 1000, "tokens_out": 200, "seconds": 4.5, "cost": "0.0", "api_cost": "0.000200", "context_max": 10000,
                   "trace": row["trace"]}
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
    rows.insert(0, payload("failure", "500", trace=rows[0]["trace_id"]))  # an attempt the gateway asked again, and the same call answered
    kept.write_text("".join(json.dumps(gateway.usage_row(row, PRICES)) + "\n" for row in rows))
    monkeypatch.setattr(gateway, "USAGE", kept)
    gateway.usage(argparse.Namespace(since=date(2026, 12, 21), by="hour"))
    lines = capsys.readouterr().out.splitlines()
    assert ("2026-12-21 10:00  openai/gpt-6-luna    calls 2  attempts 3  ok 2  refused 0  failed 0  tokens in 2500  out 500  cost $0.0000  "
            "at API price $0.0005  seconds median 4.5 slowest 9.0  largest context 10.0%") in lines
    assert ("2026-12-21 10:00  openai/gpt-6.2-sol   calls 1  attempts 1  ok 0  refused 1  failed 0  tokens in 1000  out 200  cost $0.0000  "
            "at API price n/a  seconds median 4.5 slowest 4.5  largest context 10.0%") in lines
    assert any(line.startswith("2026-12-21 11:00  openai/gpt-6-luna    calls 1") for line in lines)


def test_usage_counts_from_the_day_it_is_given(tmp_path, capsys, monkeypatch):
    kept = tmp_path / "usage.jsonl"
    kept.write_text("".join(json.dumps(gateway.usage_row(payload(at=at), PRICES)) + "\n" for at in (AT - 86400, AT)))
    monkeypatch.setattr(gateway, "USAGE", kept)
    gateway.usage(argparse.Namespace(since=date(2026, 12, 21), by="day"))
    assert capsys.readouterr().out.splitlines()[0].startswith("2026-12-21  openai/gpt-6-luna    calls 1 ")


def test_a_line_that_cannot_be_read_is_counted_and_the_rest_summed(tmp_path, capsys, monkeypatch):
    kept = tmp_path / "usage.jsonl"
    kept.write_text(json.dumps(gateway.usage_row(payload(), PRICES)) + "\n" + '{"at": "2026-12-21T15:1\n')
    monkeypatch.setattr(gateway, "USAGE", kept)
    gateway.usage(argparse.Namespace(since=date(2026, 12, 21), by="day"))
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("2026-12-21  openai/gpt-6-luna    calls 1 ") and out[-1] == "lines not read: 1"


def test_cost_is_summed_exactly():
    assert gateway.usage_row(payload(tokens=(3, 3)), {"gpt-6-luna": {"input_cost_per_token": 0.1, "output_cost_per_token": 0.2}})["api_cost"] == "0.900000"
    assert sum(Decimal(gateway.usage_row(payload(tokens=(1, 0)), {"gpt-6-luna": {"input_cost_per_token": 0.1, "output_cost_per_token": 0}})["api_cost"])
               for _ in range(3)) == Decimal("0.3")


def test_the_gateway_callback_keeps_a_call_it_is_given(tmp_path, monkeypatch):
    """LiteLLM is the gateway's own environment's; a stand-in gives the callback its base class and price list."""
    stand_in = types.ModuleType("litellm")
    stand_in.model_cost = PRICES
    logger = types.ModuleType("litellm.integrations.custom_logger")
    logger.CustomLogger = object
    for name, module in {"litellm": stand_in, "litellm.integrations": types.ModuleType("litellm.integrations"),
                         "litellm.integrations.custom_logger": logger}.items():
        monkeypatch.setitem(sys.modules, name, module)
    monkeypatch.setattr(gateway, "USAGE", tmp_path / "usage.jsonl")
    monkeypatch.delitem(sys.modules, "usage_record", raising=False)
    record = importlib.import_module("usage_record").record
    monkeypatch.setattr(sys.modules["usage_record"], "USAGE", tmp_path / "usage.jsonl")
    record.keep({"standard_logging_object": payload()})
    record.keep({})  # a call LiteLLM reports with nothing to count
    [line] = (tmp_path / "usage.jsonl").read_text().splitlines()
    assert json.loads(line)["status"] == "ok" and "Northwind" not in line
