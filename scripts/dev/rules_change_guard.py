#!/usr/bin/env python3
"""Validate changed source, merge and pipeline documents plus protected identities.

Both sides are read as installs: the base revision and the working tree are each assembled with their arks
(`ark assemble`), and a changed path under `arks/<name>/` is read at its place in the install."""
from __future__ import annotations

import argparse
import io
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path, PurePosixPath
from typing import Iterable

from edgar_warehouse import ark
from edgar_warehouse.control_contract import Blocked
from edgar_warehouse.mdm.store import Conflict, protected_change
from edgar_warehouse.rules import files


def installed_path(path: str) -> str:
    """A changed checkout path at its place in the install: an ark's `arks/<name>/<path>` is `<path>`."""
    parts = PurePosixPath(path).parts
    return PurePosixPath(*parts[2:]).as_posix() if parts[:1] == ("arks",) and len(parts) > 2 else path


def _assembled(checkout: Path, into: Path) -> Path:
    """The rules folder of `checkout` assembled with its arks, built in `into`."""
    ark.assemble(checkout, into / "install")
    return into / "install" / "rules"


def _base_rules(base: str, into: Path) -> Path:
    """The base revision's rules folder, assembled: its core and arks extracted, then installed."""
    listed = subprocess.run(["git", "ls-tree", "--name-only", base], capture_output=True, text=True, check=True)
    folders = [name for name in listed.stdout.split() if name in (*ark.FOLDERS, "arks")]
    archive = subprocess.run(["git", "archive", base, *folders], capture_output=True, check=True)
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as source:
        source.extractall(into / "checkout", filter="data")
    return _assembled(into / "checkout", into)


def _rules_parts(paths: Iterable[str]) -> list[PurePosixPath]:
    return [PurePosixPath(path) for path in paths
            if PurePosixPath(path).parts[:1] == ("rules",)]


def _source_parts(paths: Iterable[str]) -> list[PurePosixPath]:
    """The changed files under `sources/`: `sources/<name>/<file>`."""
    return [PurePosixPath(path) for path in paths if PurePosixPath(path).parts[:1] == ("sources",)]


def check_changed_documents(paths: Iterable[str], root: Path) -> list[str]:
    """Check changed source.yaml/quality.yaml, merge and pipeline documents only."""
    rules_paths = _rules_parts(paths)
    source_names = sorted({path.parts[1] for path in _source_parts(paths)
                           if len(path.parts) >= 3 and path.parts[-1] in {"source.yaml", "quality.yaml"}
                           and (files.sources_root(root) / path.parts[1] / "source.yaml").is_file()})
    pipeline_names = sorted({path.parts[2] for path in rules_paths
                             if len(path.parts) >= 4 and path.parts[1] == "pipelines"
                             and path.parts[-1] == "pipeline.yaml"
                             and (root / "pipelines" / path.parts[2] / "pipeline.yaml").is_file()})
    merge_changed = _changed_merge(paths)

    problems = []
    if source_names:
        results = files.check(source_names, root)
        problems.extend(f"{name}: {reason}" for name, reason in sorted(results.items()) if reason != "ok")
    if merge_changed:
        try:
            files.check_document("merge", files.policy(root))
        except (Blocked, Conflict, files.RulesFileError, OSError) as error:
            problems.append(f"merge: refused ({type(error).__name__}): {error}")
    for name in pipeline_names:
        try:
            files.check_document("pipeline", files.pipeline(name, root))
        except (Blocked, Conflict, files.RulesFileError, OSError) as error:
            problems.append(f"pipeline:{name}: refused ({type(error).__name__}): {error}")
    return problems


def _contracts(body: object, name: str) -> dict[str, dict]:
    if not isinstance(body, dict):
        raise files.RulesFileError(f"{name}: source document must be a mapping")
    contracts = body.get("dataset_contracts") or {}
    if not isinstance(contracts, dict):
        raise files.RulesFileError(f"{name}: Dataset Contracts must be a mapping")
    found = {}
    for code, spec in contracts.items():
        contract = spec.get("contract") if isinstance(spec, dict) else None
        if not isinstance(code, str) or not isinstance(contract, dict):
            raise files.RulesFileError(f"{name}: Dataset Contract entries need a contract mapping")
        found[code] = contract
    return found


def read_contracts(path: Path) -> dict[str, dict]:
    """Read Dataset Contracts without expanding or validating unrelated source sections."""
    return _contracts(files.load(path), str(path))


def contract_identity_problems(source: str, before: dict[str, dict], after: dict[str, dict]) -> list[str]:
    problems = []
    for code in sorted(before.keys() & after.keys()):
        try:
            protected_change(before[code], after[code])
        except Conflict as error:
            problems.append(f"{source} {code}: {str(error).split(': ', 1)[-1]}; register a new source code")
    return problems


def _base_source(before_root: Path, name: str) -> dict[str, dict] | None:
    path = files.sources_root(before_root) / name / "source.yaml"
    if not path.is_file():
        return None  # A valid base with no such source means this source is new.
    return read_contracts(path)


def _changed_source_names(paths: Iterable[str]) -> list[str]:
    return sorted({path.parts[1] for path in _source_parts(paths)
                   if len(path.parts) == 3 and path.parts[2] == "source.yaml"})


def _changed_merge(paths: Iterable[str]) -> bool:
    """A merge document changed: one under `rules/merge/`, or a source's part of the policy (`sources/<name>/merge.yaml`)."""
    paths = list(paths)
    return (any(len(path.parts) >= 3 and path.parts[1] == "merge" and path.suffix in {".yaml", ".yml"}
                for path in _rules_parts(paths))
            or any(len(path.parts) == 3 and path.parts[2] == files.SOURCE_POLICY for path in _source_parts(paths)))


def _rule_map(policy: dict) -> dict[tuple[str, str, str], dict]:
    return {(kind, rule["rule_id"], str(rule.get("version"))): rule
            for kind, block in (policy.get("kinds") or {}).items()
            for rule in block.get("rules") or []}


def merge_identity_problems(before_policy: dict, after_policy: dict) -> list[str]:
    before = _rule_map(before_policy)
    after = _rule_map(after_policy)
    return [f"{kind}/{rule_id}@{version}: rule changed under the same version; use a new version"
            for (kind, rule_id, version), rule in sorted(after.items())
            if (kind, rule_id, version) in before and before[(kind, rule_id, version)] != rule]


def _merge_identity_problems(before_root: Path, root: Path) -> list[str]:
    try:
        return merge_identity_problems(files.policy(before_root), files.policy(root))
    except (files.RulesFileError, OSError, KeyError, TypeError, AttributeError) as error:
        return [f"merge: identity comparison refused ({type(error).__name__})"]


def check_changed_rules(paths: Iterable[str], base: str, root: Path) -> list[str]:
    """`root` is the working tree's assembled rules folder; `paths` are checkout paths."""
    paths = [installed_path(path) for path in paths]
    problems = check_changed_documents(paths, root)
    sources = [name for name in _changed_source_names(paths)
               if (files.sources_root(root) / name / "source.yaml").is_file()]
    merge = _changed_merge(paths) and not any(problem.startswith("merge:") for problem in problems)
    if not sources and not merge:
        return problems
    revision = subprocess.run(["git", "rev-parse", "--verify", f"{base}^{{commit}}"],
                              capture_output=True, text=True, check=False)
    if revision.returncode:
        return [*problems, f"base revision is unavailable ({base})"]
    with tempfile.TemporaryDirectory() as temporary:
        try:
            before_root = _base_rules(base, Path(temporary))
        except (subprocess.CalledProcessError, ark.ArkError, OSError) as error:
            return [*problems, f"could not assemble the base Rules ({type(error).__name__})"]
        for name in sources:
            try:
                before = _base_source(before_root, name)
                after = read_contracts(files.sources_root(root) / name / "source.yaml")
            except (files.RulesFileError, OSError) as error:
                problems.append(f"source:{name}: Dataset Contract identity comparison refused ({type(error).__name__})")
                continue
            if before is not None:
                problems.extend(contract_identity_problems(name, before, after))
        if merge:
            problems.extend(_merge_identity_problems(before_root, root))
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check changed Rules documents and protected identities only")
    parser.add_argument("base", help="Git base revision to compare against")
    parser.add_argument("changed_paths", type=Path, help="newline-delimited changed paths from overlap_guard")
    parser.add_argument("--root", type=Path, help="An assembled rules folder (default: the working tree, assembled)")
    args = parser.parse_args(argv)
    try:
        paths = args.changed_paths.read_text(encoding="utf-8").splitlines()
        with tempfile.TemporaryDirectory() as temporary:
            root = args.root or _assembled(files.CHECKOUT, Path(temporary))
            problems = check_changed_rules(paths, args.base, root)
    except (OSError, ark.ArkError) as error:
        print(f"rules_change_guard: cannot read the changed Rules ({type(error).__name__}: {error})", file=sys.stderr)
        return 1
    if problems:
        for problem in problems:
            print(f"rules_change_guard: {problem}", file=sys.stderr)
        return 1
    print("rules_change_guard: changed Rules documents and protected identities pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
