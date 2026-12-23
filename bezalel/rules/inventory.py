"""The inventory every destination reads: each Governed Dataset (a source) with its parts, made from the rules alone.

No file holds it and none is edited: `build` reads the rules, so a new source enters by adding its files. Its version is
the rules digest, which says that something changed, not which dataset. A destination adapter (the catalog plan is the
first) reads this and never another destination.

The `masters` are the mastered entity types: for each, its identifiers with their limits, the datasets that fill it and its
exposure. A dataset holds: its `owner` team and `certified` entry (or none); its `exposure` (the layer the ceiling lets leave the
stores); its feeds and, for each silver table, the description, its domains (the configured data products naming it), the `parent`
table whose key it carries (or none), columns with their sensitivity labels, the targets that
land it (its lineage), and its quality rules, each with the `case` name a result is posted under. The mastered-record
rules of its Dataset Contracts are in `mastered_quality_rules`. Results are a per-load fact the catalog holds, not part of
the inventory; the `case` names are the link.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from . import certified, files


def rules_digest(root: Path) -> str:
    """Which rules the inventory shows: one sha256 over every rules file."""
    digest = hashlib.sha256()
    provider_part = files.PROVIDERS.removesuffix(".yaml") + "."
    named = [(location(root, path), path) for folder in (root, files.sources_root(root)) for path in folder.rglob("*.yaml")
             if path.name not in (files.INPUTS, files.PROVIDERS) and not path.name.startswith(provider_part)]
    for name, path in sorted(named):
        digest.update(name.encode() + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()


def location(root: Path, path: Path) -> str:
    """A rules or source file's name: relative to the rules folder, or (a source) as `sources/...` beside it."""
    return (path.relative_to(root) if path.is_relative_to(root) else path.relative_to(root.parent)).as_posix()


def build(root: Path | None = None, bodies: dict | None = None) -> dict:
    """The inventory of the rules under `root` (the sources already read may be given as `bodies`, by their file)."""
    root = Path(root or files.ROOT)
    bodies = bodies if bodies is not None else {
        path: files.load_source(path) for path in sorted(files.sources_root(root).glob("*/source.yaml"))}
    if any(path.parent.name == CORE for path in bodies):
        raise ValueError(f"A source cannot be named {CORE}: the core silver tables are the dataset of that name")
    layers = certified.ceiling_layers(root) or set()
    domains = _domains(root)
    datasets = [_dataset(path, body, layers, domains) for path, body in sorted(bodies.items())]
    if core := _core(root, layers, domains):
        datasets.append(core)
    return {"version": rules_digest(root), "datasets": sorted(datasets, key=lambda item: item["key"]),
            "masters": _masters(root, bodies, layers)}


CORE = "core"


def dataset_key(root: Path, path: Path) -> str:
    """The dataset a silver spec file belongs to: its source, or `core` for the tables of the rules' own `silver/` folder."""
    return CORE if path.parent == Path(root) / "silver" else path.parent.name


def _core(root: Path, layers: set[str], domains: dict[str, list[str]]) -> dict | None:
    """The core silver tables (`silver/` beside the sources, owned by `silver/owner.yaml`) as a dataset of their own."""
    folder = root / "silver"
    specs = certified.silver_specs(folder, strict=True)
    if not specs:
        return None
    owner = (files.load(folder / "owner.yaml") or {}).get("owner") if (folder / "owner.yaml").is_file() else None
    if owner is not None:
        files.check_owner(owner, folder / "owner.yaml")
    return {"key": CORE, "owner": owner, "certified": None,
            "exposure": {"layer": "silver", "within_ceiling": "silver" in layers}, "feeds": [],
            "tables": [_table(spec, [], domains.get(spec["table"], [])) for _, spec in sorted(specs.items())],
            "mastered_quality_rules": {}}


def dataset(path: Path) -> dict:
    """One source's dataset, from its `source.yaml` alone: its exposure and its tables' domains are the whole inventory's to say."""
    return _dataset(path, files.load_source(path), set(), {})


def _dataset(path: Path, body: dict, layers: set[str], domains: dict[str, list[str]]) -> dict:
    key = path.parent.name
    targets = {name: certified.landed(target) for name, target in ((body.get("bookkeeping") or {}).get("targets") or {}).items()}
    tables = [_table(spec, [name for name, landed in sorted(targets.items()) if spec["table"] in landed],
                     domains.get(spec["table"], []))
              for spec in sorted(certified.silver_specs(path.parent, strict=True).values(), key=lambda item: item["table"])]
    return {"key": key, "owner": body.get("owner"), "certified": body.get("certified"),
            "exposure": {"layer": "silver", "within_ceiling": "silver" in layers},
            "feeds": sorted(((body.get("acquisition") or {}).get("feeds") or {})),
            "tables": tables, "mastered_quality_rules": _mastered(body)}


def _table(spec: dict, landed_by: list[str], domains: list[str]) -> dict:
    return {"name": spec["table"], "description": spec.get("definition"), "grain": spec.get("grain"),
            "key": list(spec["key"]), "load_mode": spec["load_mode"], "landed_by": landed_by, "domains": domains,
            "parent": spec.get("master_through"),
            "columns": [{"name": c["name"], "type": c["type"], "nullable": c["nullable"],
                         "definition": c.get("definition"), "sensitivity": c.get("sensitivity")} for c in spec["columns"]],
            "quality_rules": [{"id": rule["id"], "kind": rule["check"], "failure_action": rule["on_fail"],
                               "why": rule["why"], "case": f"{spec['table']}.{rule['id']}",
                               **({"column": rule["column"]} if "column" in rule else {})}
                              for rule in spec.get("dq_checks") or []]}


LIMITS = ("forward", "reverse")  # how many values a master holds of an identifier; how many masters one value names


def entity_types_of(adapter: dict, known: set[str]) -> list[str]:
    """The kinds a dataset's records become, among those with merge rules."""
    named = {adapter.get("kind"), (adapter.get("classification") or {}).get("kind"),
             *(adapter.get("kind_values") or {}).values()}
    return sorted(k for k in named if k in known)


def _masters(root: Path, bodies: dict, layers: set[str]) -> list[dict]:
    """Each mastered kind (the merge rules' `kinds`): its identifiers with their limits (the merge enforces them; they are not DQ Checks and carry no result), the datasets whose records become it, and its exposure."""
    entity_types = files.policy(root).get("kinds") or {}
    fed: dict[str, list[dict]] = {entity_type: [] for entity_type in entity_types}
    for path, body in sorted(bodies.items()):
        for code, entry in sorted((body.get("dataset_contracts") or {}).items()):
            for entity_type in entity_types_of((entry.get("contract") or {}).get("adapter") or {}, set(entity_types)):
                fed[entity_type].append({"dataset": path.parent.name, "code": code})
    found = []
    for entity_type, rules in sorted(entity_types.items()):
        identifiers = []
        for name, spec in sorted((rules.get("identifiers") or {}).items()):
            claim = spec.get("claim") or {}
            identifiers.append({"name": name, "authority": spec.get("authority"),
                                "claim": {side: claim[side] for side in LIMITS if claim.get(side) is not None}})
        found.append({"kind": entity_type, "version": rules.get("version"), "identifiers": identifiers, "fed_by": fed[entity_type],
                      "exposure": {"layer": "mdm", "within_ceiling": "mdm" in layers}})
    return found


def _domains(root: Path) -> dict[str, list[str]]:
    """The domains of the data products (`sources/catalog-products*.yaml`) that name a table, by table."""
    found: dict[str, set[str]] = {}
    for product in (files.combined(files.sources_root(root) / "catalog-products.yaml").get("products") or {}).values():
        for table in product.get("tables") or []:
            found.setdefault(table, set()).add(product["domain"])
    return {table: sorted(names) for table, names in found.items()}


def _mastered(body: dict) -> dict[str, list[dict]]:
    found = {}
    for code, entry in sorted((body.get("dataset_contracts") or {}).items()):
        rules = ((entry.get("contract") or {}).get("quality") or {}).get("dq_checks") or []
        if rules:
            found[code] = [{"id": rule["id"], "test": rule.get("test"), "failure_action": rule.get("on_fail"),
                            "case": f"{code}.{rule['id']}"} for rule in rules]
    return found
