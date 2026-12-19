"""A local LiteLLM gateway that serves subscription and API-key models as OpenAI chat endpoints.

Run with: uv run --no-project --with 'litellm[proxy]==1.114.2' python gateway.py <init|login|up|check|stop>

Its files live in one owner-only folder (GATEWAY_DIR, default ~/.config/bezalel/model-gateway): gateway.env holds the
gateway's master key and provider keys, litellm.yaml its models. No command prints a key or a token.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HOME = Path(os.environ.get("GATEWAY_DIR", Path.home() / ".config/bezalel/model-gateway"))
ENV, CONFIG, LOG = HOME / "gateway.env", HOME / "litellm.yaml", HOME / "proxy.log"
PORT = 4000
KEYS = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY"}


def read_env(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    pairs = (line.split("=", 1) for line in path.read_text().splitlines() if "=" in line and not line.startswith("#"))
    return {key.strip(): value.strip() for key, value in pairs}


def write_private(path: Path, text: str) -> None:
    path.write_text(text)
    path.chmod(0o600)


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
    HOME.mkdir(parents=True, exist_ok=True)
    HOME.chmod(0o700)
    env = {key: value for key, value in read_env(ENV).items() if value}
    env.setdefault("LITELLM_MASTER_KEY", "sk-" + secrets.token_urlsafe(32))
    for model in roles.values():
        key = KEYS.get(model.split("/", 1)[0])
        if key:
            env.setdefault(key, "")
    write_private(ENV, "".join(f"{key}={value}\n" for key, value in env.items()))
    models = []
    for model in sorted(set(roles.values())):
        params = {"model": model}
        key = KEYS.get(model.split("/", 1)[0])
        if key:
            params["api_key"] = f"os.environ/{key}"
        models.append({"model_name": alias(model), "litellm_params": params})
    config = {
        "model_list": models,
        "litellm_settings": {"drop_params": True, "num_retries": 3, "request_timeout": 600},
        "general_settings": {"master_key": "os.environ/LITELLM_MASTER_KEY"},
    }
    write_private(CONFIG, json.dumps(config, indent=2) + "\n")
    print(f"models: {len(models)}; config and keys file written to {HOME}")
    for key in KEYS.values():
        if key in env and not env[key]:
            print(f"SET: {key} in {ENV}, in your own terminal")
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
    lines, seen = [], set()
    for line in app_env.read_text().splitlines():
        key = line.split("=", 1)[0].strip()
        if key in values:
            lines.append(f"{key}={values[key]}")
            seen.add(key)
        else:
            lines.append(line)
    lines += [f"{key}={value}" for key, value in values.items() if key not in seen]
    app_env.write_text("\n".join(lines) + "\n")
    print(f"wired roles {', '.join(roles)} in {app_env}: {len(values)} settings; the unwired file is {backup.name}")


def login(_: argparse.Namespace) -> None:
    from litellm.llms.chatgpt.authenticator import Authenticator

    Authenticator().get_access_token()
    print("ChatGPT login saved")


def listener() -> int | None:
    """The process listening on the gateway's port, found by the port itself."""
    found = subprocess.run(["lsof", "-t", f"-iTCP:{PORT}", "-sTCP:LISTEN"], capture_output=True, text=True).stdout.split()
    return int(found[0]) if found else None


def up(_: argparse.Namespace) -> None:
    if listener():
        sys.exit(f"port {PORT} is already served; `check` says whether it is this gateway, `stop` frees it")
    env = os.environ | {key: value for key, value in read_env(ENV).items() if value}
    binary = Path(sys.executable).parent / "litellm"
    command = [str(binary), "--config", str(CONFIG), "--host", "127.0.0.1", "--port", str(PORT)]
    with LOG.open("ab") as log:
        process = subprocess.Popen(command, env=env, stdout=log, stderr=log, start_new_session=True)
    for _ in range(90):
        if process.poll() is not None:
            sys.exit(f"gateway exited with {process.returncode}; read {LOG}")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health/liveliness", timeout=2):
                print(f"gateway up on 127.0.0.1:{PORT}")
                return
        except OSError:
            time.sleep(1)
    sys.exit(f"gateway did not answer in 90 s; read {LOG}")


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
    except (OSError, KeyError, ValueError) as error:
        return f"failed ({type(error).__name__})"
    if not structured:
        return "ok" if content.strip() else "empty"
    try:
        parsed = json.loads(content)
        return "ok" if isinstance(parsed, dict) and "answer" in parsed else "no answer field"
    except ValueError:
        return "not JSON"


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


def stop(_: argparse.Namespace) -> None:
    pid = listener()
    if not pid:
        print("gateway was not running")
        return
    os.kill(pid, signal.SIGTERM)
    for _ in range(30):
        if not listener():
            print("gateway stopped")
            return
        time.sleep(1)
    sys.exit(f"port {PORT} is still served after 30 s")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    setup = commands.add_parser("init", help="write the models and keys file; optionally wire an app's env file")
    setup.add_argument("--role", action="append", required=True, type=role, help="ROLE=provider/model, such as REASONING=chatgpt/gpt-6.2-sol")
    setup.add_argument("--app-env", help="the app's env file whose <ROLE>_ENDPOINT, _API_KEY and _MODEL to set")
    setup.add_argument("--endpoint", default=f"http://host.docker.internal:{PORT}/v1", help="the gateway as the app reaches it")
    commands.add_parser("login", help="ChatGPT device login (interactive: run it in your own terminal)")
    commands.add_parser("up", help="start the gateway in the background")
    test = commands.add_parser("check", help="a plain and a structured chat call for each model")
    test.add_argument("--container", help="also call through the app's own clients in this container")
    commands.add_parser("stop", help="stop the gateway")
    args = parser.parse_args()
    {"init": init, "login": login, "up": up, "check": check, "stop": stop}[args.command](args)


if __name__ == "__main__":
    main()
