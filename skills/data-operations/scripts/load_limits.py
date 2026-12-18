#!/usr/bin/env python3
"""The limits a running load follows, kept outside its image, and the commands that set them.

    load_limits.py show                                   the limits now, with their version
    load_limits.py set [--store-workers N] [--lanes N] [--step NAME=N]... [--unset-step NAME]... [--pause LANE]... [--resume LANE]...
                       [--drain | --no-drain] [--clear] [--reason "<why>"]   change them; a running load follows within a minute

Scaling up comes first. A change that scales anything down (fewer workers, a lane held, a drain) is refused without
`--reason`, and the load's state file shows the reason.

Limits are one JSON object, every key optional; `{}` is the load jobs file's own limits:
    {"store_workers": 8, "lanes": 16, "steps": {"<subpipeline>": 2}, "paused_lanes": ["<lane>"], "drain": false, "reason": "<why>"}

`lanes` is the lanes a load starts with (the lane count is fixed when it starts; a change reaches the next load).

A load reads them from `LOAD_LIMITS`: `ssm:<parameter name>` (its AWS parameter) or a file. This command reads and writes the same
place: `LOAD_LIMITS` when set, else the AWS parameter `PARAMETER`, so it needs an AWS login only for the parameter. A load on this Mac
(`infra/load-pipeline/load.sh`) uses the file `limits.json` in its logs folder, and says so. One reader in the load keeps the last good
value beside its state file (`<state>.limits`), which every subpipeline reads. The load decides none of them: whoever sets them does
(`load_scale.py`, or by hand).
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
PARAMETER = "/edgartools-prod-load/limits"
REGION = "us-east-1"
STORE = "hosted"  # the load jobs file's store a hosted load writes to
REASON_CHARS = 200
# The limits that are one whole number: what lowering one takes away, and how a load's state line names it.
SCALARS = {"store_workers": ("the database's workers", "store {}"), "lanes": ("the lanes a load starts with", "{} lanes")}


def parse(text: str, steps: list[dict]) -> dict:
    """The limits a value states, or a ValueError naming what is wrong: an unknown key or lane, or a count that is no positive whole
    number. A limit of a subpipeline the load jobs no longer name is left out and listed under `ignored`."""
    try:
        held = json.loads(text)
    except ValueError:
        raise ValueError("not JSON") from None
    if not isinstance(held, dict):
        raise ValueError("not a JSON object")
    if unknown := sorted(set(held) - {"store_workers", "lanes", "steps", "paused_lanes", "drain", "reason"}):
        raise ValueError(f"unknown key {', '.join(unknown)}")

    def count(value, what: str) -> None:
        if type(value) is not int or value < 1:
            raise ValueError(f"{what} is not a positive whole number")

    for key in SCALARS:
        if key in held:
            count(held[key], key)
    by_step = held.get("steps", {})
    if not isinstance(by_step, dict):
        raise ValueError("steps is not an object of subpipeline names and counts")
    names = {step["name"] for step in steps}
    for name, value in by_step.items():
        count(value, f"the workers of {name}")
    if gone := sorted(set(by_step) - names):  # a subpipeline the load jobs no longer name (renamed, split): its limit is dropped, the rest stand
        held = {**held, "steps": {name: value for name, value in by_step.items() if name in names}, "ignored": gone}
        if not held["steps"]:
            del held["steps"]
    paused = held.get("paused_lanes", [])
    if not isinstance(paused, list) or not all(isinstance(lane, str) for lane in paused):
        raise ValueError("paused_lanes is not a list of lane names")
    if unknown := sorted(lane for lane in set(paused) if not (lane.isdigit() and int(lane) >= 1)):
        raise ValueError(f"no lane named {', '.join(unknown)}")
    if not isinstance(held.get("drain", False), bool):
        raise ValueError("drain is not true or false")
    reason = held.get("reason")
    if reason is not None and not (isinstance(reason, str) and 0 < len(reason.strip()) <= REASON_CHARS):
        raise ValueError(f"reason is not a text of at most {REASON_CHARS} characters")
    return held


def said(limits: dict) -> str:
    """The limits in one line of a load's state file."""
    parts = [named.format(limits[key]) for key, (_, named) in SCALARS.items() if key in limits]
    parts += [f"{name} {count}" for name, count in sorted(limits.get("steps", {}).items())]
    if limits.get("paused_lanes"):
        parts.append(f"paused lanes {', '.join(sorted(limits['paused_lanes']))}")
    if limits.get("drain"):
        parts.append("draining")
    if limits.get("ignored"):
        parts.append(f"ignored {', '.join(limits['ignored'])} (no such subpipeline)")
    stated = "; ".join(parts) or "the load jobs file's own"
    return f"{stated} (reason: {' '.join(limits['reason'].split())})" if limits.get("reason") else stated


def parameters():
    import boto3
    from botocore.config import Config

    return boto3.client("ssm", region_name=REGION, config=Config(connect_timeout=5, read_timeout=10, retries={"max_attempts": 2}))


def read(source: str, client=parameters) -> tuple[str, str] | None:
    """The value a source holds and its version; None when it cannot be read (the last good limits stand)."""
    try:
        if source.startswith("ssm:"):
            held = client().get_parameter(Name=source[len("ssm:"):])["Parameter"]
            return held["Value"], str(held["Version"])
        text = Path(source).read_text()
        return text, hashlib.sha256(text.encode()).hexdigest()[:8]
    except Exception:  # noqa: BLE001  a client's error can quote an address: no reading
        return None


def stated_lanes(source: str | None, steps: list[dict]) -> int | None:
    """The lanes a load is to start with, as its limits state them; None when none are stated or the limits cannot be read."""
    found = read(source) if source else None
    if found is None:
        return None
    try:
        return parse(found[0], steps).get("lanes")
    except ValueError:
        return None


def applied_path(state: Path) -> Path:
    return state.with_name(state.name + ".limits")


def keep(state: Path, limits: dict) -> None:
    """Put the limits where every subpipeline of the load reads them, whole."""
    path = applied_path(state)
    path.parent.mkdir(parents=True, exist_ok=True)
    spare = path.with_name(path.name + ".new")
    spare.write_text(json.dumps(limits))
    spare.replace(path)


def applied(state: Path) -> dict:
    """The limits the load follows now; `{}` when none were ever read."""
    try:
        return json.loads(applied_path(state).read_text())
    except (OSError, ValueError):
        return {}


def changed(limits: dict, args) -> dict:
    """The limits after the changes a `set` command names."""
    new = {} if args.clear else dict(limits)
    new.pop("reason", None)  # a reason is of one change
    new.pop("ignored", None)  # a limit that named no subpipeline is not carried into the next value
    for key in SCALARS:
        if getattr(args, key) is not None:
            new[key] = getattr(args, key)
    by_step = dict(new.get("steps", {}))
    for pair in args.step:
        name, mark, count = pair.partition("=")
        if not mark or not count.isdigit():
            raise ValueError(f"--step takes NAME=N, not {pair}")
        by_step[name] = int(count)
    for name in args.unset_step:
        by_step.pop(name, None)
    paused = (set(new.get("paused_lanes", [])) | set(args.pause)) - set(args.resume)
    if args.drain is not None:
        new["drain"] = args.drain
    for key, value in (("steps", by_step), ("paused_lanes", sorted(paused))):
        if value:
            new[key] = value
        else:
            new.pop(key, None)
    return new


def scales_down(old: dict, new: dict, store_rule: int, step_rules: dict[str, int]) -> list[str]:
    """What a change takes away from the load, against the limits before it and, where none was stated, the rules'."""
    taken = [what for key, (what, _) in SCALARS.items() if new.get(key, store_rule) < old.get(key, store_rule)]
    for name in sorted(set(old.get("steps", {})) | set(new.get("steps", {}))):
        if new.get("steps", {}).get(name, step_rules[name]) < old.get("steps", {}).get(name, step_rules[name]):
            taken.append(f"the workers of {name}")
    if lanes := sorted(set(new.get("paused_lanes", [])) - set(old.get("paused_lanes", []))):
        taken.append(f"lane {', '.join(lanes)} held")
    if new.get("drain") and not old.get("drain"):
        taken.append("a drain")
    return taken


def rules() -> tuple[int, dict[str, int]]:
    """The database's workers and each subpipeline's, as the load jobs file states them."""
    import load_jobs

    from bezalel.rules import files

    store = files.combined(files.ROOT / "load-jobs.yaml")["stores"][STORE]
    return load_jobs.rule_workers(store), {step["name"]: step["workers"] for step in load_jobs.load_jobs()}


def jobs() -> list[dict]:
    from bezalel.rules import files

    rules = files.combined(files.ROOT / "load-jobs.yaml")
    return rules["subpipelines"] if "subpipelines" in rules else rules["steps"]


def where() -> str:
    """The place the limits are kept: `LOAD_LIMITS` (`ssm:<name>` or a file) when set, else the load's AWS parameter."""
    return os.environ.get("LOAD_LIMITS") or f"ssm:{PARAMETER}"


def store(client, limits: dict, source: str | None = None) -> str:
    """Write the limits to the place they are kept (a file is replaced whole); the new version."""
    source, value = source or where(), json.dumps(limits, sort_keys=True)
    if source.startswith("ssm:"):
        return str(client().put_parameter(Name=source[len("ssm:"):], Value=value, Type="String", Overwrite=True)["Version"])
    path = Path(source)
    path.parent.mkdir(parents=True, exist_ok=True)
    spare = path.with_name(path.name + ".new")
    spare.write_text(value)
    spare.replace(path)
    return hashlib.sha256(value.encode()).hexdigest()[:8]


def main(argv: list[str] | None = None, client=parameters) -> int:
    parser = argparse.ArgumentParser(prog="load_limits.py", description="The limits a running load follows.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("show", help="the limits now, with their version")
    setting = commands.add_parser("set", help="change the limits")
    for key in SCALARS:
        setting.add_argument(f"--{key.replace('_', '-')}", type=int)
    for flag in ("step", "unset-step", "pause", "resume"):
        setting.add_argument(f"--{flag}", action="append", default=[])
    drain = setting.add_mutually_exclusive_group()
    drain.add_argument("--drain", dest="drain", action="store_true", default=None, help="start no more subpipelines; the load ends unfinished")
    drain.add_argument("--no-drain", dest="drain", action="store_false")
    setting.add_argument("--clear", action="store_true", help="drop every limit first")
    setting.add_argument("--reason", help="why: needed to scale anything down")
    args = parser.parse_args(argv)
    source = where()
    found = ("{}", "none") if not source.startswith("ssm:") and not Path(source).exists() else read(source, client)  # no file: none stated
    if found is None:
        print("the limits cannot be read: " + ("check the AWS login and that the load machine is deployed" if source.startswith("ssm:")
                                                else "the limits file is not readable"), file=sys.stderr)
        return 1
    value, version = found
    if args.command == "show":
        print(f"version {version} ({'the AWS parameter ' + source[4:] if source.startswith('ssm:') else source}): {value}")
        return 0
    try:
        try:
            limits = parse(value, jobs())
            if limits.get("ignored"):
                print(f"dropped {', '.join(limits['ignored'])} from the limits: no such subpipeline")
        except ValueError:
            if not args.clear:
                raise
            limits = {}  # a value no load follows takes nothing away
        new = changed(limits, args)
        if args.reason:
            new["reason"] = args.reason
        parse(json.dumps(new), jobs())
        if (taken := scales_down(limits, new, *rules())) and not args.reason:
            raise ValueError(f"scaling down ({', '.join(taken)}) needs --reason")
    except ValueError as wrong:
        print(f"limits unchanged: {wrong}", file=sys.stderr)
        return 1
    print(f"version {store(client, new, source)}: {said(new)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
