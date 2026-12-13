"""The one shape of a load target: extract, master, silver, record.

A target in `source.yaml` says only what is its own:

    extract:   the source's last rules file (or files). Each rules file says what it reads in its own `pass`
               block, so the passes follow from the files; a target may give a file its own `context`
               (`{file: ..., context: ...}`), or instead name each pass itself
    capture:   `copy` or `provider`, for a target that only brings files in
    master:    the table and Dataset Contract its records are mastered under (none: nothing is mastered)
    silver:    the tables it lands (`land`) or builds from stored rows (`derive`), in order

and `expand` gives the steps the engine runs. A step's key, leases and checks follow from what it does, and
what a pass waits for follows from what it reads, so no target writes them; the record step always comes last
and waits for every step nothing else waits for.
"""
from __future__ import annotations

from pathlib import Path

# What each kind of step is to the engine: its operation, key, leases and checks.
KINDS = {
    "read": ("source.read", "{unit}", ["artifact:{destination}"], "source.output"),
    "combine": ("source.combine", "{unit}", ["artifact:{destination}"], "source.combined"),
    "prepare": ("mdm.prepare", "{unit}", ["artifact:{destination}"], "mdm.prepared"),
    "merge": ("mastering.merge", "{batch_id}", ["mdm:consumer:{consumer}"], "mdm.committed"),
    # A landing unit leases its own part of the table, so a step's units land side by side; the writer's table
    # lock, held for the merge of its staged rows only, keeps two deliveries apart.
    "land": ("silver.land", "{unit}", ["silver:{silver}:{unit}"], "silver.landed"),
    "derive": ("silver.derive", "{unit}", ["silver:{silver}", "silver:{reads}"], "silver.derived"),
    "record": ("journal.record", "{unit}", ["artifact:{destination}"], "journal.recorded"),
}
# A capture brings files in before any extract: a copy of files already held, or a fetch from the provider.
CAPTURES = {
    "copy": ("artifact.copy", "{artifact_id}", ["artifact:{destination}"], []),
    "provider": ("provider.capture", "{accession_number}", ["provider:{provider}", "output:{destination}"], ["capture.verified"]),
}
# A load records its quality results: a step that lands silver rows or merges records also names its evidence check.
QUALITY_EVIDENCE = {"land": "silver.quality.evidence.v2", "merge": "mdm.quality.evidence.v1"}
TARGET_CHECKS = ["manifest.hash", "work.accounting", "journal.delivered"]
SHAPE = frozenset({"extract", "master", "silver"})


class ShapeError(ValueError):
    pass


def _step(kind: str, name: str, requires: list, *, units=None, inputs=None) -> dict:
    operation, key, leases, check = KINDS[kind]
    step = {"name": name, "operation": operation, "requires": list(requires), "key": key, "leases": list(leases),
            "checks": ["input.hash", "output.receipt", check, *([QUALITY_EVIDENCE[kind]] if kind in QUALITY_EVIDENCE else [])]}
    if units is not None:
        step["units"] = units
    if inputs:
        step["input"] = inputs
    return step


def _waits(inputs: dict) -> list:
    """The passes a pass reads from, in the order it names them: it waits for those and nothing else."""
    named = [lookup["from"] for lookup in (inputs.get("lookups") or {}).values() if "from" in lookup]
    named += [reading.get("step") or reading.get("all") for reading in (inputs.get("readings") or {}).values()]
    named += [inputs["pieces"]["step"]] if "step" in (inputs.get("pieces") or {}) else []
    return list(dict.fromkeys(name for name in named if name))


def _extract(name: str, entry, before: str | None) -> dict:
    if isinstance(entry, str) and before:  # the record pass: this rules file over the pass before it
        entry = {"read": entry, "pieces": {"step": before}}
    kinds = [kind for kind in ("read", "combine") if isinstance(entry, dict) and kind in entry]
    if len(kinds) != 1 or "requires" in entry or "name" in entry:
        raise ShapeError("An extract pass has one of `read` or `combine`; what it waits for follows from what it reads")
    (kind,) = kinds
    inputs = {key: value for key, value in entry.items() if key not in (kind, "units")}
    if entry[kind] is not None:  # the rules file it reads with; none is the source's own file
        inputs = {"contract": entry[kind], **inputs}
    return _step(kind, name, _waits(inputs), units=entry.get("units"), inputs=inputs)


def _reads(block: dict):
    """Every place a pass names another pass: (holder, key)."""
    for lookup in (block.get("lookups") or {}).values():
        if "from" in lookup:
            yield lookup, "from"
    for reading in (block.get("readings") or {}).values():
        for key in ("step", "all"):
            if key in reading:
                yield reading, key
    if "step" in (block.get("pieces") or {}):
        yield block["pieces"], "step"


def _copies(expr) -> bool:
    """An expression that only copies a path, or an object of such copies."""
    if not isinstance(expr, dict) or len(expr) != 1:
        return False
    ((call, args),) = expr.items()
    if call == "value":
        return isinstance(args, dict) and set(args) == {"path"}
    return call == "object" and isinstance(args, dict) and set(args) <= {"fields", "omit_nulls"} \
        and all(_copies(field) for field in (args.get("fields") or {}).values())


def _only_copies(read) -> bool:
    """A reading whose every column copies its input: it reads and writes each row again and adds nothing."""
    tables = (read or {}).get("tables") or {}
    columns = [column for table in tables.values() for column in (table.get("columns") or {}).values()]
    return bool(columns) and all(_copies(column) for column in columns)


def follow(leaves: list, folder) -> dict:
    """The passes behind a target's rules files, each after the passes it reads.

    A rules file says what it reads in its own `pass` block: its files, units and context, and the other rules
    files it looks up, joins or reads over. The target names only the last file (or files); a pass is named
    after its file unless the block names it.
    """
    from . import files

    passes, names = {}, {}

    def visit(ref: str, base) -> str:
        path = (base / ref) if "/" not in ref else base.parent / ref
        if path in names:
            return names[path]
        body = files.load(path)
        block = body.get("pass")
        if not isinstance(block, dict):
            raise ShapeError(f"{path.parent.name}/{path.name} has no `pass` block saying what it reads")
        if set(block) - {"name"} == {"pieces"} and _only_copies(body.get("read")):
            raise ShapeError(f"{path.name} only copies {block['pieces'].get('step')}'s rows: let the target take that "
                             "step's table (each row is the record), and compute any per-row value in the read")
        block = {key: ({name: dict(item) for name, item in value.items()} if key in ("lookups", "readings")
                       else dict(value) if key == "pieces" else value) for key, value in block.items()}
        for holder, key in _reads(block):
            if not str(holder[key]).endswith(".yaml"):
                raise ShapeError(f"{path.name}: a pass names the rules file it reads, not {holder[key]!r}")
            holder[key] = visit(holder[key], path.parent)
        name = block.pop("name", path.stem.replace("-", "_"))
        if name in passes:
            raise ShapeError(f"Two passes of one target are named {name}")
        contract = None if path == folder / "source.yaml" else path.name if path.parent == folder \
            else f"{path.parent.name}/{path.name}"
        passes[name] = {"combine" if "readings" in block else "read": contract, **block}
        names[path] = name
        return name

    for leaf in leaves:
        if isinstance(leaf, str):
            visit(leaf, folder)
        elif isinstance(leaf, dict) and set(leaf) == {"file", "context"} and isinstance(leaf["context"], dict):
            last = passes[visit(leaf["file"], folder)]  # this target's own values for the context its last file states
            last["context"] = {**last.get("context", {}), **leaf["context"]}
        else:
            raise ShapeError("A target names its last rules file, or that `file` with the `context` it gives it")
    return passes


def _snapshots(folder) -> set:
    """The tables of the source's silver specs (`silver-*.yaml`) that are snapshots."""
    from .files import load

    found = (load(path) for path in sorted(Path(folder).glob("silver-*.yaml"))) if folder is not None else ()
    return {spec["table"] for spec in found if isinstance(spec, dict) and spec.get("load_mode") == "snapshot"}


def _silver_keys(folder) -> dict:
    """Each silver table's key, from the source's silver specs and the shared ones (`rules/silver`)."""
    from .files import ROOT, load

    paths = [*sorted(Path(folder).glob("silver-*.yaml")), *sorted((ROOT / "silver").glob("silver-*.yaml"))]
    return {spec["table"]: spec.get("key") for spec in map(load, paths) if isinstance(spec, dict) and "table" in spec}


def _declared_keys(target: dict, folder) -> None:
    """A landed table declares its silver table's key in the contract it is read by, so source processing refuses a
    key repeated in one source extract and silver applies the rows by that key without checking them again."""
    lands = [entry["land"] for entry in target.get("silver", []) if isinstance(entry, dict) and isinstance(entry.get("land"), dict)]
    if not lands or folder is None or not isinstance(target.get("extract"), str):
        return
    from .files import load

    tables = ((load(Path(folder) / target["extract"]) or {}).get("read") or {}).get("tables") or {}
    keys = _silver_keys(folder)
    for land in lands:
        want, declared = keys.get(land.get("silver")), (tables.get(land.get("table")) or {}).get("key")
        if want is None:  # no spec of that table in these rules: nothing to compare with (its registration refuses it)
            continue
        if declared is None:
            raise ShapeError(f"{land.get('table')} lands in silver.{land.get('silver')} but declares no key in {target['extract']}")
        if declared != want:
            raise ShapeError(f"{land.get('table')} declares key {declared}, silver.{land.get('silver')}'s key is {want}")


def _silver(entry: dict, default: list, folder=None) -> dict:
    kinds = [kind for kind in ("land", "derive") if kind in entry]
    if not isinstance(entry, dict) or len(kinds) != 1 or not isinstance(entry.get("name"), str) \
            or set(entry) - {"name", "requires", *kinds}:
        raise ShapeError("A silver step has a name and one of `land` or `derive`")
    (kind,) = kinds
    step = _step(kind, entry["name"], entry.get("requires", default), inputs={"keys": entry[kind]})
    if kind == "land" and entry["land"].get("silver") in _snapshots(folder):
        # A snapshot delivery deletes every row it lacks, so units each holding their own keys would erase each other.
        raise ShapeError(f"{entry['name']}: silver.{entry['land']['silver']} is a snapshot table; derive it whole, "
                         "do not land it")
    return step


def _capture(target: dict, provider: str | None) -> dict:
    kind = target["capture"]
    if kind not in CAPTURES or set(target) & (SHAPE | {"steps"}):
        raise ShapeError(f"`capture` is one of {sorted(CAPTURES)} and the target's only step")
    if kind == "provider" and target.get("grain") == "run":
        raise ShapeError("A provider capture holds the provider's shared lease, so it runs by the unit: remove `grain: run`")
    if kind == "provider" and provider is None:
        raise ShapeError("A provider capture holds its provider's lease: the source's feeds name one provider")
    operation, key, leases, checks = CAPTURES[kind]
    rest = {name: value for name, value in target.items() if name != "capture"}
    leases = [lease.replace("{provider}", provider) if provider else lease for lease in leases]
    return {**rest, "steps": [{"name": "capture", "operation": operation, "requires": [], "key": key,
                              "leases": leases, "checks": ["input.hash", "output.receipt", *checks]}],
            "checks": target.get("checks", list(TARGET_CHECKS))}


def expand(target: dict, folder=None, provider: str | None = None) -> dict:
    """The target with its steps written out; one that already lists steps is returned as it is. `provider` is the
    provider the source's feeds name, whose lease a provider capture holds."""
    if isinstance(target, dict) and "capture" in target:
        return _capture(target, provider)
    if not isinstance(target, dict) or not SHAPE & set(target):
        return target
    if "steps" in target:
        raise ShapeError("A target lists steps or is written in the one shape, not both")
    passes = target.get("extract")
    if isinstance(passes, (str, list)) and passes and folder is not None:
        passes = follow([passes] if isinstance(passes, str) else passes, folder)
    if not isinstance(passes, dict) or not passes:
        raise ShapeError("A target's `extract` names its last rules file, or each pass by name")
    steps = []
    for name, entry in passes.items():
        steps.append(_extract(name, entry, steps[-1]["name"] if steps else None))
    last = [steps[-1]["name"]]
    master = target.get("master")
    if master is not None:
        if not isinstance(master, dict) or "keys" not in master or set(master) - {"keys", "readings", "requires", "names"}:
            raise ShapeError("`master` has keys")
        prepare, merge = (master.get("names") or {}).get("prepare", "prepare"), (master.get("names") or {}).get("merge", "merge")
        steps.append(_step("prepare", prepare, master.get("requires", last),
                           inputs={"keys": master["keys"],  # it reads the last pass whole unless it says otherwise
                                   "readings": master.get("readings", {last[0]: {"all": last[0]}})}))
        steps.append(_step("merge", merge, [prepare]))
        last = [merge]
    _declared_keys(target, folder)
    base = last  # a landing waits for what it lands from; a derived table for the step before it
    for entry in target.get("silver", []):
        steps.append(_silver(entry, base if "land" in entry else last, folder))
        last = [steps[-1]["name"]]
    checks = list(TARGET_CHECKS)
    if target.get("record", True):
        waited = {name for step in steps for name in step["requires"]}
        leaves = [step["name"] for step in steps if step["name"] not in waited]
        steps.append(_step("record", (target.get("names") or {}).get("record", "processed"), leaves))
    else:  # a second pass over files another target records
        checks.remove("journal.delivered")
    rest = {key: value for key, value in target.items() if key not in (*SHAPE, "names", "record")}
    return {**rest, "steps": steps, "checks": target.get("checks", checks)}


def expand_source(body: dict, folder=None) -> dict:
    """A source document with every target in the one shape written out. `folder` is the source's rules
    folder: a target that names its last rules file is followed from there."""
    targets = ((body.get("bookkeeping") or {}).get("targets")) if isinstance(body, dict) else None
    if isinstance(targets, dict):
        feeds = ((body.get("acquisition") or {}).get("feeds") or {}).values()
        named = {(f["provider"]["name"] if isinstance(f["provider"], dict) else f["provider"])
                 for f in feeds if isinstance(f, dict) and f.get("provider")}
        provider = next(iter(named)) if len(named) == 1 else None
        body["bookkeeping"]["targets"] = {name: expand(target, folder, provider) for name, target in targets.items()}
    return body
