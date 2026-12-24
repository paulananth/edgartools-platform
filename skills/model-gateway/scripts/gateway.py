"""A local LiteLLM gateway that serves subscription and API-key models as OpenAI chat endpoints.

Run with: uv run --no-project --with 'litellm[proxy]==1.114.2' python gateway.py <init|login|up|check|usage|stop>

Its files live in one owner-only folder (GATEWAY_DIR, default ~/.config/bezalel/model-gateway): gateway.env holds the
gateway's master key and provider keys, litellm.yaml its models, usage.jsonl one line of counts per call. No command prints a key
or a token.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import statistics
import subprocess
import sys
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).parent))
from local_service import Service, private_folder, read_env, set_env, write_private  # noqa: E402

HOME = Path(os.environ.get("GATEWAY_DIR", Path.home() / ".config/bezalel/model-gateway"))
ENV, CONFIG, USAGE = HOME / "gateway.env", HOME / "litellm.yaml", HOME / "usage.jsonl"
PORT = 4000
GATEWAY = Service("gateway", PORT, "/health/liveliness", HOME / "proxy.log", HOME / "gateway.pid")
KEYS = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY"}
ET = ZoneInfo("America/New_York")
PLAN = "claude-plan/"  # a Claude plan, through the signed-in `claude` command (claude_plan.py)


def alias(model: str) -> str:
    """The name the app sends: `openai/` makes AutoOntology use its OpenAI chat client."""
    return "openai/" + model.split("/", 1)[1]


def role(text: str) -> tuple[str, str]:
    name, _, model = text.partition("=")
    if not name or "/" not in model:
        raise argparse.ArgumentTypeError(f"{text!r} is not ROLE=provider/model")
    return name, model


def init(args: argparse.Namespace) -> None:
    roles = dict(args.role)
    names = {model: alias(model) for model in roles.values()}
    if len(set(names.values())) < len(names):
        sys.exit("two models of different providers share one name; serve one of them")
    private_folder(HOME)
    env = {key: value for key, value in read_env(ENV).items() if value}
    env.setdefault("LITELLM_MASTER_KEY", "sk-" + secrets.token_urlsafe(32))
    for model in roles.values():
        key = KEYS.get(model.split("/", 1)[0])
        if key:
            env.setdefault(key, "")
    write_private(ENV, "".join(f"{key}={value}\n" for key, value in env.items()))
    models = []
    for model in sorted(set(roles.values())):
        params = {"model": model} | ({"reasoning_effort": args.effort} if args.effort else {})
        key = KEYS.get(model.split("/", 1)[0])
        if key:
            params["api_key"] = f"os.environ/{key}"
        if model.startswith(PLAN):
            params["num_retries"] = 0  # a call asked again spends the plan again
            params["allowed_openai_params"] = ["reasoning_effort"]  # LiteLLM drops it for a provider it does not know
        models.append({"model_name": alias(model), "litellm_params": params})
    config = {
        "model_list": models,
        # every call is kept as counts (usage_record.py); a plan's usage limit lasts until it resets, so its refusal is not asked again
        "litellm_settings": {"drop_params": True, "num_retries": 3, "request_timeout": 600, "callbacks": ["usage_record.record"]},
        "router_settings": {"retry_policy": {"RateLimitErrorRetries": 0}},
        "general_settings": {"master_key": "os.environ/LITELLM_MASTER_KEY"},
    }
    if any(model.startswith(PLAN) for model in roles.values()):
        config["litellm_settings"]["custom_provider_map"] = [
            {"provider": PLAN.rstrip("/"), "custom_handler": "claude_plan_handler.handler"}]
    write_private(CONFIG, json.dumps(config, indent=2) + "\n")
    print(f"models: {len(models)}; config and keys file written to {HOME}")
    for key in KEYS.values():
        if key in env and not env[key]:
            print(f"SET: {key} in {ENV}, in your own terminal")
    if GATEWAY.running():
        print("RESTART: the running gateway refuses a model it did not start with: `stop`, `up`, `check`")
    if args.app_env:
        wire(Path(args.app_env).expanduser(), roles, env["LITELLM_MASTER_KEY"], args.endpoint)


def wire(app_env: Path, roles: dict[str, str], master_key: str, endpoint: str) -> None:
    """Point each role of the app's env file at the gateway, keeping every other line; the first wiring keeps a copy."""
    backup = app_env.with_name(app_env.name + ".before-gateway")
    if not backup.exists():
        shutil.copy2(app_env, backup)
    values = {}
    for role, model in roles.items():
        values |= {f"{role}_ENDPOINT": endpoint, f"{role}_API_KEY": master_key, f"{role}_MODEL": alias(model)}
    set_env(app_env, values)
    print(f"wired roles {', '.join(roles)} in {app_env}: {len(values)} settings; the unwired file is {backup.name}")


def login(_: argparse.Namespace) -> None:
    from litellm.llms.chatgpt.authenticator import Authenticator

    Authenticator().get_access_token()
    print("ChatGPT login saved")


def up(_: argparse.Namespace) -> None:
    command = [str(Path(sys.executable).parent / "litellm"), "--config", str(CONFIG), "--host", "127.0.0.1", "--port", str(PORT)]
    env = {key: value for key, value in read_env(ENV).items() if value}
    GATEWAY.up(command, env | {"PYTHONPATH": str(Path(__file__).parent)})  # the gateway imports usage_record from here


def call(model: str, key: str, structured: bool) -> str:
    body = {"model": model, "max_tokens": 8192, "messages": [{"role": "user", "content": "Reply with the word ok."}]}
    if structured:
        schema = {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"],
                  "additionalProperties": False}
        body["response_format"] = {"type": "json_schema", "json_schema": {"name": "reply", "schema": schema, "strict": True}}
    request = urllib.request.Request(
        f"http://127.0.0.1:{PORT}/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            content = json.load(response)["choices"][0]["message"]["content"] or ""
    except urllib.error.HTTPError as error:
        try:
            kind = json.loads(error.read())["error"]["type"]
        except (ValueError, KeyError, TypeError):
            kind = "unknown"
        return f"refused {error.code} ({kind})"
    except (OSError, KeyError, IndexError, TypeError, ValueError) as error:
        return f"failed ({type(error).__name__})"
    return judge(content, structured)


def judge(content: str, structured: bool) -> str:
    """A plain answer is any text; a structured one is exactly the schema: one field, `answer`, holding text."""
    if not isinstance(content, str):
        return "not text"
    if not structured:
        return "ok" if content.strip() else "empty"
    try:
        parsed = json.loads(content)
    except ValueError:
        return "not JSON"
    if not isinstance(parsed, dict) or set(parsed) != {"answer"}:
        return "not the schema"
    return "ok" if isinstance(parsed["answer"], str) and parsed["answer"].strip() else "empty answer"


CONTAINER_CHECK = """
from pydantic import BaseModel
from auto_ontology.utils.llm_invoke import get_llm_client, get_non_reasoning_llm_client
class Reply(BaseModel):
    answer: str
for role, build in (("REASONING", get_llm_client), ("NON_REASONING", get_non_reasoning_llm_client)):
    try:
        reply = build().with_structured_output(Reply).invoke("Reply with the word ok.")
        print(role, "structured: ok" if reply.answer else "structured: empty")
    except Exception as error:
        print(role, "structured: failed", type(error).__name__)
"""


def check(args: argparse.Namespace) -> None:
    if not GATEWAY.running():
        sys.exit(f"the gateway is not serving port {PORT}; run `up`")
    key = read_env(ENV).get("LITELLM_MASTER_KEY", "")
    models = [entry["model_name"] for entry in json.loads(CONFIG.read_text())["model_list"]]
    passed = bool(models)
    for model in models:
        plain, structured = call(model, key, False), call(model, key, True)
        passed &= plain == structured == "ok"
        print(f"{model}: plain {plain}; structured {structured}")
    if args.container:
        result = subprocess.run(["docker", "exec", args.container, "python", "-c", CONTAINER_CHECK],
                                capture_output=True, text=True)
        lines = [line for line in result.stdout.splitlines() if " structured: " in line]
        passed &= result.returncode == 0 and bool(lines) and all("structured: ok" in line for line in lines)
        print("\n".join(f"{args.container} {line}" for line in lines) or f"{args.container}: exit {result.returncode}")
    print("PASS" if passed else "FAIL")
    sys.exit(0 if passed else 1)


def usage_row(payload: dict, api_prices: dict) -> dict:
    """One attempt as LiteLLM reports it to a callback, reduced to its counts: no message, answer or error text, which can hold sampled
    rows. `trace` joins the attempts of one call the gateway asked again. `cost` is what the provider charges (a ChatGPT plan charges no
    call); `api_cost` is what the same tokens cost on the model's own API (LiteLLM's price list), None when it lists no price; both are
    exact decimals written as text. `context_max` is the input the model takes."""
    code = str((payload.get("error_information") or {}).get("error_code") or "")
    status = "ok" if payload.get("status") == "success" else "refused" if code == "429" else f"failed {code or 'unknown'}"
    served_by, tokens_in, tokens_out = payload.get("model") or "", payload.get("prompt_tokens") or 0, payload.get("completion_tokens") or 0
    price = api_prices.get(served_by.split("/")[-1]) or {}
    per_in, per_out = price.get("input_cost_per_token"), price.get("output_cost_per_token")
    api_cost = (None if per_in is None or per_out is None
                else str((tokens_in * Decimal(str(per_in)) + tokens_out * Decimal(str(per_out))).quantize(Decimal("0.000001"))))
    return {"at": datetime.fromtimestamp(payload["startTime"], timezone.utc).isoformat(), "model": payload.get("model_group") or served_by,
            "served_by": served_by, "status": status, "tokens_in": tokens_in, "tokens_out": tokens_out,
            "seconds": round(payload["endTime"] - payload["startTime"], 3), "cost": str(Decimal(str(payload.get("response_cost") if payload.get("response_cost") is not None else 0))),
            "api_cost": api_cost, "context_max": ((payload.get("model_map_information") or {}).get("model_map_value") or {}).get("max_input_tokens"),
            "trace": payload.get("trace_id")}


def read_usage(lines: list[str]) -> tuple[list[dict], int]:
    """The kept lines, each with `start`, its attempt's start as a time; a line cut short, say by a stop while it was written, is
    counted, not read."""
    rows, unread = [], 0
    for line in lines:
        try:
            row = json.loads(line)
            row["start"] = datetime.fromisoformat(row["at"])
            rows.append(row)
        except (ValueError, KeyError, TypeError):
            unread += 1
    return rows, unread


def usage(args: argparse.Namespace) -> None:
    """The calls kept since a day, by ET hour or day and model. A call is its attempts (one `trace`); it ended as its last attempt did, and
    its tokens and cost are all its attempts'. Seconds and context are per attempt."""
    if not USAGE.exists():
        sys.exit(f"no call kept yet: {USAGE} is written by a gateway started with `up`")
    shape = "%Y-%m-%d %H:00" if args.by == "hour" else "%Y-%m-%d"
    groups = defaultdict(list)
    rows, unread = read_usage(USAGE.read_text().splitlines())
    for row in rows:
        at = row["start"].astimezone(ET)
        if at.date() >= args.since:
            groups[at.strftime(shape), row["model"]].append(row)
    for (period, model), rows in sorted(groups.items()):
        calls = {}
        for row in rows:
            calls[row.get("trace") or id(row)] = row["status"]  # the last attempt of each call
        ended, seconds = list(calls.values()), [row["seconds"] for row in rows]
        priced = [Decimal(row["api_cost"]) for row in rows if row.get("api_cost") is not None]
        shares = [row["tokens_in"] / row["context_max"] for row in rows if row.get("context_max")]
        print(f"{period}  {model:<20} calls {len(calls)}  attempts {len(rows)}  ok {ended.count('ok')}  refused {ended.count('refused')}  "
              f"failed {len(ended) - ended.count('ok') - ended.count('refused')}  tokens in {sum(row['tokens_in'] for row in rows)}  "
              f"out {sum(row['tokens_out'] for row in rows)}  cost ${sum(Decimal(str(row.get('cost') or 0)) for row in rows):.4f}  "
              f"at API price {f'${sum(priced):.4f}' if priced else 'n/a'}  seconds median {round(statistics.median(seconds), 3)} "
              f"slowest {max(seconds)}  largest context {f'{100 * max(shares):.1f}%' if shares else 'n/a'}")
    if unread:
        print(f"lines not read: {unread}")


def stop(_: argparse.Namespace) -> None:
    GATEWAY.stop()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    setup = commands.add_parser("init", help="write the models and keys file; optionally wire an app's env file")
    setup.add_argument("--role", action="append", required=True, type=role, help="ROLE=provider/model, such as REASONING=chatgpt/gpt-6.2-sol")
    setup.add_argument("--effort", choices=("low", "medium", "high", "xhigh"), help="how hard every served model reasons; left out, the provider decides")
    setup.add_argument("--app-env", help="the app's env file whose <ROLE>_ENDPOINT, _API_KEY and _MODEL to set")
    setup.add_argument("--endpoint", default=f"http://host.docker.internal:{PORT}/v1", help="the gateway as the app reaches it")
    commands.add_parser("login", help="ChatGPT device login (interactive: run it in your own terminal)")
    commands.add_parser("up", help="start the gateway in the background")
    test = commands.add_parser("check", help="a plain and a structured chat call for each model")
    test.add_argument("--container", help="also call through the app's own clients in this container")
    used = commands.add_parser("usage", help="the calls kept: count, outcome, tokens and time by model and ET hour or day")
    used.add_argument("--since", type=date.fromisoformat, default=datetime.now(ET).date(), help="the first ET day counted, YYYY-MM-DD (default today)")
    used.add_argument("--by", choices=("hour", "day"), default="hour")
    commands.add_parser("stop", help="stop the gateway")
    args = parser.parse_args()
    {"init": init, "login": login, "up": up, "check": check, "usage": usage, "stop": stop}[args.command](args)


if __name__ == "__main__":
    main()
