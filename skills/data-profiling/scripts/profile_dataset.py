"""Execute one caller-registered captured-file profiling task and emit its receipt."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import stat
import sys
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
from zipfile import BadZipFile

import duckdb
import yaml

import profile_data
from profiling import inputs, report, run


TOOL = "profile_dataset"
VERSION = 1
ARTIFACTS = ("findings.yaml", "REPORT.md", report.FINGERPRINTS, "invalid_rows.jsonl")
FORMATS = inputs.TABULAR | inputs.RECORDS | {"zip"}
LABEL = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*")
SHA256 = re.compile(r"[0-9a-f]{64}")

TASK_HELP = """\
Caller-registered task JSON:
{
  "version": 1, "task_id": "sample-discovery", "name": "Sample",
  "capture_root": "/path/to/captures", "private_root": "/path/to/private",
  "output": "sample-findings",
  "inputs": {"sample": {"path": "sample.csv", "sha256": "<retained SHA-256>"}},
  "settings": {"limit_gb": 5, "sample": 100000, "seed": 0, "kinds": []}
}

Use absolute root paths and capture paths relative to capture_root.
private_root must be owner-only and outside any checkout. For a fresh
run, output is one new directory name under private_root.
"""


def _object(pairs: list[tuple[str, object]]) -> dict:
    body = dict(pairs)
    if len(body) != len(pairs):
        raise ValueError("task or receipt has duplicate JSON fields")
    return body


def _json(path: Path) -> dict:
    result = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_object)
    if not isinstance(result, dict):
        raise ValueError("task or receipt must be a JSON object")
    return result


def _label(value: object) -> bool:
    return isinstance(value, str) and LABEL.fullmatch(value) is not None


def _root(value: object) -> Path:
    if not isinstance(value, str) or not Path(value).is_absolute():
        raise ValueError("capture_root and private_root must be absolute paths")
    return Path(value).resolve(strict=True)


def _private(path: Path) -> None:
    mode = path.stat()
    if not (stat.S_ISDIR(mode.st_mode) and mode.st_uid == os.getuid() and mode.st_mode & 0o077 == 0):
        raise ValueError("output directories must be private to the caller")
    if any((parent / ".git").exists() for parent in (path, *path.parents)):
        raise ValueError("profiling output must be outside a repository")


def _scope(task: dict) -> tuple[dict[str, str], dict[str, str], SimpleNamespace, Path]:
    if task.keys() != {"version", "task_id", "name", "capture_root", "private_root", "output", "inputs", "settings"}:
        raise ValueError("task fields do not match the profiling contract")
    if task["version"] != VERSION or not _label(task["task_id"]):
        raise ValueError("invalid profiling task version or task_id")
    if not isinstance(task["name"], str) or not task["name"].strip() or not _label(task["output"]):
        raise ValueError("task requires a dataset name and one output directory name")
    capture_root, private_root = _root(task["capture_root"]), _root(task["private_root"])
    _private(private_root)
    out = private_root / task["output"]
    if not capture_root.is_dir() or out.is_symlink() or out.is_relative_to(capture_root) or capture_root.is_relative_to(out):
        raise ValueError("profiling output must be separate from the capture root and cannot be a link")

    settings = task["settings"]
    if not isinstance(settings, dict) or settings.keys() != {"limit_gb", "sample", "seed", "kinds"}:
        raise ValueError("task settings must specify limit_gb, sample, seed and kinds")
    limit, sample, seed, kinds = (settings[key] for key in ("limit_gb", "sample", "seed", "kinds"))
    if (type(limit) not in (float, int) or not math.isfinite(limit * inputs.GB) or limit * inputs.GB < 1
            or type(sample) is not int or sample < 1 or type(seed) is not int
            or not isinstance(kinds, list) or not all(_label(kind) for kind in kinds)):
        raise ValueError("invalid profiling settings")
    if len(set(kinds)) != len(kinds):
        raise ValueError("duplicate master entity types")

    if not isinstance(task["inputs"], dict) or not task["inputs"]:
        raise ValueError("task requires at least one named capture")
    sources, expected = {}, {}
    for name, spec in sorted(task["inputs"].items()):
        if not _label(name) or not isinstance(spec, dict) or spec.keys() != {"path", "sha256"}:
            raise ValueError("each capture requires a simple name, relative path and sha256")
        rel, sha = spec["path"], spec["sha256"]
        if (not isinstance(rel, str) or not rel or Path(rel).is_absolute() or ".." in Path(rel).parts
                or rel.startswith("env:") or not isinstance(sha, str) or not SHA256.fullmatch(sha)):
            raise ValueError("invalid capture path or sha256")
        path = (capture_root / rel).resolve(strict=True)
        if (not path.is_relative_to(capture_root) or not path.is_file() or "#" in str(path)
                or inputs.format_of(path) not in FORMATS):
            raise ValueError("each capture must be a supported local file inside capture_root")
        if str(path) in expected:
            raise ValueError("the same capture appears more than once")
        sources[name], expected[str(path)] = str(path), sha
    args = SimpleNamespace(name=task["name"], entity_types=",".join(kinds), limit_gb=limit, sample=sample, seed=seed)
    return sources, expected, args, out


def _capture_results(findings: dict, expected: dict[str, str]) -> None:
    dataset = findings["dataset"]
    seen = set()
    for item in dataset["inputs"]:
        path, marker, _member = item["location"].partition("#")
        if path not in expected or (not marker and item["sha256"] != expected[path]):
            raise ValueError("profiled input does not match the registered capture")
        seen.add(path)
    if seen != expected.keys() or any(item["format"] in FORMATS for item in dataset["not_read"]):
        raise ValueError("not every registered capture or supported member was readable")


def _artifacts(out: Path, basis: dict | None = None) -> dict[str, str]:
    """Read back all four outputs; reuse compares bytes to a caller-retained receipt."""
    _private(out)
    hashes = {}
    for name in ARTIFACTS:
        path = out / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"missing or linked profiling artifact: {name}")
        with path.open("rb") as handle:
            if basis is None:
                digest = hashlib.file_digest(handle, "sha256")
            elif name == "invalid_rows.jsonl":
                digest = hashlib.sha256()
                for line in handle:
                    if not isinstance(json.loads(line), dict):
                        raise ValueError("invalid row evidence is not a JSON object")
                    digest.update(line)
            else:
                data = handle.read()
                digest = hashlib.sha256(data)
                if name == "findings.yaml":
                    findings = yaml.safe_load(data)
                    dataset = findings.get("dataset") if isinstance(findings, dict) else None
                    if not isinstance(dataset, dict) or dataset.get("profiled_with") != basis or not findings.get("parts"):
                        raise ValueError("findings do not match the profiling task")
                elif name == "REPORT.md" and not data.startswith(b"# Profiling report: "):
                    raise ValueError("invalid profiling report")
                elif name == report.FINGERPRINTS and not isinstance(json.loads(data), dict):
                    raise ValueError("invalid profiling fingerprints")
            hashes[name] = digest.hexdigest()
    return hashes


def _execute(task: dict, prior: dict | None) -> dict:
    sources, expected, args, out = _scope(task)
    started = run.now()
    if prior is None and out.exists():
        raise ValueError("output already exists; supply the caller's receipt to reuse it or choose a new output")
    basis = profile_data.profiled_with(sources, args)
    if any(item["sha256"] != expected[item["location"]] for item in basis["inputs"].values()):
        raise ValueError("capture sha256 differs from the registered task")
    binding = {"task_id": task["task_id"], "output": str(out), "profiled_with": basis}
    if prior is not None:
        if (prior.get("version") != VERSION or prior.get("tool") != TOOL or prior.get("scope") != binding
                or prior.get("status") not in ("executed", "reused_verified")):
            raise ValueError("receipt does not match the current profiling task")
        hashes = _artifacts(out)
        if hashes != prior.get("artifacts"):
            raise ValueError("profiling artifacts differ from the retained receipt")
        status = "reused_verified"
    else:
        with profile_data._work() as work:
            findings = run.profile_inputs(sources, args.name, int(args.limit_gb * inputs.GB), args.sample, args.seed,
                                          tuple(args.entity_types.split(",")) if args.entity_types else (), work)
        _capture_results(findings, expected)
        findings["dataset"]["profiled_with"] = basis
        out.mkdir(mode=0o700)  # exclusive: no path that already holds findings is written
        report.write(findings, out)
        hashes = _artifacts(out, basis)
        status = "executed"
    return {"version": VERSION, "tool": TOOL, "attempt": uuid4().hex, "status": status,
            "started_at": started, "completed_at": run.now(), "scope": binding, "artifacts": hashes}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="profile_dataset.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter, epilog=TASK_HELP)
    parser.add_argument("--task", type=Path, required=True, help="caller-registered JSON task")
    parser.add_argument("--reuse", type=Path, help="receipt retained by the caller for this task (verify without profiling)")
    args = parser.parse_args(argv)
    try:
        receipt = _execute(_json(args.task), _json(args.reuse) if args.reuse else None)
    except (OSError, ValueError, BadZipFile) as error:
        parser.exit(1, f"{TOOL}: {error}\n")
    except (duckdb.Error, yaml.YAMLError):
        parser.exit(1, f"{TOOL}: could not read the profiling input or output\n")
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
