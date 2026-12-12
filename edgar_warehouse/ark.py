"""`ark install` and `ark remove`: an ark copied into the rules folder and the folders beside it, and taken out again.

An ark folder holds `ark.yaml` (its name, version, layer and the domain arks it needs) and `rules/`, `sources/` and
`destination/` laid out like the install. Install checks everything before writing anything, copies the files in and
records them in the rules folder's `arks.yaml`; remove takes out exactly the files recorded there.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from edgar_warehouse.rules import files

RECORD = "arks.yaml"
FOLDERS = ("rules", "sources", "destination")
LAYERS = ("domain", "source")


class ArkError(Exception):
    pass


def _target(rules: Path, relative: str) -> Path:
    """Where an ark's file lands: `rules/` in the rules folder, `sources/` and `destination/` beside it."""
    top, _, rest = relative.partition("/")
    if ".." in Path(relative).parts:
        raise ArkError(f"{relative}: an ark's file stays inside the install")
    return (rules if top == "rules" else rules.parent / top) / rest


def _record(rules: Path) -> dict:
    path = rules / RECORD
    return (files.load(path) or {}).get("arks") or {} if path.is_file() else {}


def _write(rules: Path, arks: dict) -> None:
    (rules / RECORD).write_text(files.dumps({"arks": arks}), encoding="utf-8")


def install(folder: Path, rules: Path) -> dict:
    """Copy the ark in `folder` into the install whose rules folder is `rules`, and record it."""
    meta_path = folder / "ark.yaml"
    if not meta_path.is_file():
        raise ArkError(f"{folder} has no ark.yaml")
    meta = files.load(meta_path) or {}
    name, layer, needs = meta.get("name"), meta.get("layer"), meta.get("needs") or []
    if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9-]*", name):
        raise ArkError(f"{meta_path}: name is a lower-case word")
    if (layer not in LAYERS or "version" not in meta or not isinstance(needs, list)
            or not all(isinstance(need, str) for need in needs)):
        raise ArkError(f"{meta_path}: states version, layer ({' or '.join(LAYERS)}) and needs (a list of names)")
    arks = _record(rules)
    refused = [f"{name} is installed (version {arks[name]['version']})"] if name in arks else []
    refused += [f"{name} needs {need}, which is not installed" for need in needs if need not in arks]
    refused += [f"{name} needs {need}, which is a {arks[need]['layer']} ark, not a domain ark" for need in needs
                if need in arks and arks[need]["layer"] != "domain"]
    found = [path for path in folder.rglob("*") if path != meta_path and (path.is_file() or path.is_symlink())]
    refused += [f"{path.relative_to(folder)} is a link" for path in found if path.is_symlink()]
    copied = sorted(path.relative_to(folder).as_posix() for path in found if not path.is_symlink())
    refused += [f"{relative} sits outside {', '.join(FOLDERS)}" for relative in copied
                if relative.split("/")[0] not in FOLDERS or "/" not in relative]
    refused += [f"{relative} exists" for relative in copied if _target(rules, relative).exists()]
    refused += [f"{relative} is the record of installed arks" for relative in copied
                if _target(rules, relative) == rules / RECORD]
    if refused:
        raise ArkError(f"refusing to install {folder}:\n" + "\n".join(refused))
    written = []
    try:
        for relative in copied:
            target = _target(rules, relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(folder / relative, target)
            written.append(target)
    except OSError:
        for target in written:  # a copy that fails leaves the install as it was
            target.unlink(missing_ok=True)
        raise
    arks[name] = {"version": meta["version"], "layer": layer, "needs": needs, "files": copied}
    _write(rules, arks)
    return {"ok": True, "installed": name, "files": len(copied)}


def remove(name: str, rules: Path) -> dict:
    """Take out the files the named ark recorded, and its record."""
    arks = _record(rules)
    if name not in arks:
        raise ArkError(f"no ark named {name} is installed")
    if needing := sorted(other for other, entry in arks.items() if name in (entry.get("needs") or [])):
        raise ArkError(f"{', '.join(needing)} needs {name}: remove it first")
    for relative in arks[name]["files"]:
        target = _target(rules, relative)
        target.unlink(missing_ok=True)
        for parent in target.parents:  # the folders it leaves empty, up to the rules folder and the install
            if parent in (rules, rules.parent) or not parent.is_dir() or any(parent.iterdir()):
                break
            parent.rmdir()
    del arks[name]
    _write(rules, arks)
    return {"ok": True, "removed": name}


def register(subparsers) -> None:
    group = subparsers.add_parser("ark", help="Install or remove an ark of rules, sources and destination files")
    commands = group.add_subparsers(dest="ark_command", required=True)
    put = commands.add_parser("install", help="Copy an ark folder into the rules folder and record it")
    put.add_argument("folder")
    put.add_argument("--root", default=str(files.ROOT), help="The rules folder")
    put.set_defaults(handler=lambda args: _run(install, Path(args.folder), Path(args.root)))
    take = commands.add_parser("remove", help="Take out exactly the files an ark recorded")
    take.add_argument("name")
    take.add_argument("--root", default=str(files.ROOT), help="The rules folder")
    take.set_defaults(handler=lambda args: _run(remove, args.name, Path(args.root)))


def _run(action, subject, rules: Path) -> int:
    try:
        report = action(subject, rules)
    except ArkError as refusal:
        report = {"ok": False, "error": str(refusal)}
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["ok"] else 1
