"""Rules files: the YAML a person edits, read and written exactly.

A rules file holds JSON values only, so what a reader sees is what a digest
covers. Plain YAML guesses types (`yes`, `010`, `2026-09-25`, an empty value),
and a guess would change a digest without anyone seeing it. So the loader:
- reads an unquoted `null`, `true`, `false` or JSON number as that value;
- refuses any other unquoted value YAML would read as a non-string, and says
  to quote it;
- reads every other unquoted value, and every key, as text;
- refuses duplicate keys, anchors, aliases, tags and more than one document.

The writer quotes any string the loader would not read back as that string.
"""

from __future__ import annotations

import copy
import os
import re
import shutil
from pathlib import Path
from typing import Any

import yaml

# The rules folder: `BEZALEL_RULES_ROOT` when set. Else, in an installed data
# skill bundle (mastering to-do 21), the rules it was built with, read only:
# `BUNDLED` exists only beside an installed copy of this file. Else, in a
# checkout, its assembled install: the core's `rules/`, `sources/` and
# `destination/` with every ark under `arks/` installed (`bezalel ark assemble`).
BUNDLE_DATA = Path(__file__).resolve().parents[1] / "bundle_data"
BUNDLED = BUNDLE_DATA / "rules"
CHECKOUT = Path(__file__).resolve().parents[2]
INSTALL = CHECKOUT / "install"
ROOT = Path(os.environ.get("BEZALEL_RULES_ROOT") or (BUNDLED if BUNDLED.is_dir() else INSTALL / "rules"))


INPUTS = "inputs.yaml"  # a source's deliveries by name: where its files are, not how they are read, so no rules version holds it


def sources_root(root: Path | None = None) -> Path:
    """The sources folder: the folder `sources` beside the rules folder (the repository's `sources/`, the bundle's, or the
    one beside an `BEZALEL_RULES_ROOT` or a root a caller passes). Sources and their mappings are not rules, so they live
    beside them; `skill install --rules <folder>` copies `sources/` beside the copied folder. The one place that
    names the folder: refuses when it is missing, since a glob over a missing folder finds nothing without a word."""
    folder = Path(root or ROOT).parent / "sources"
    if not folder.is_dir():
        raise RulesFileError(f"No sources folder beside the rules folder: expected {folder}")
    return folder


def entity_types(root: Path | None = None) -> list[dict]:
    """The codes of RDM code set entity-types, at the version the engine catalog pins; none when no ark gives kinds."""
    pin = combined((root or ROOT) / "mastering" / "engine-v1.yaml").get("kinds")
    if pin is None:
        return []
    if not isinstance(pin, dict):
        raise RulesFileError("The engine catalog pins its entity types as an RDM code set")
    return published_reference(pin, root)


def context_subjects(root: Path | None = None) -> frozenset[str]:
    """Configured context namespace, independent of any store implementation."""
    return frozenset({*(code["code"] for code in entity_types(root)), "relationship"})


def assembled_or_refuse() -> None:
    """A checkout's commands read its assembled install; before it is assembled there is nothing to read."""
    if not ROOT.is_dir():
        raise RulesFileError(f"No rules folder at {ROOT} (BEZALEL_RULES_ROOT)" if os.environ.get("BEZALEL_RULES_ROOT")
                             else f"No rules folder at {ROOT}: run `bezalel ark assemble`")


def writable(root: Path) -> Path:
    """`root`, unless it is the bundled copy, which a reinstall replaces."""
    if Path(root).resolve().is_relative_to(BUNDLE_DATA):
        raise ValueError("The bundled rules are read only: copy them with "
                         "`bezalel skill install --rules <folder>` and set BEZALEL_RULES_ROOT")
    return Path(root)


_JSON_INT = re.compile(r"-?(?:0|[1-9][0-9]*)")
_JSON_FLOAT = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][-+]?[0-9]+)?")
_LITERALS = {"null": None, "true": True, "false": False}
_STR = "tag:yaml.org,2002:str"
_RESOLVER = yaml.resolver.Resolver()
# Keep the same node/event validation with the compiled parser when available.
_RULES_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


class RulesFileError(ValueError):
    """A rules file that does not hold exactly one JSON document."""


def _where(name: str, node_or_event) -> str:
    return f"{name}:{node_or_event.start_mark.line + 1}"


def _plain(value: str) -> tuple[bool, Any]:
    """How the loader reads an unquoted value: (allowed, value)."""
    if value in _LITERALS:
        return True, _LITERALS[value]
    if _JSON_INT.fullmatch(value):
        return True, int(value)
    if _JSON_FLOAT.fullmatch(value):
        return True, float(value)
    if _RESOLVER.resolve(yaml.ScalarNode, value, (True, False)) != _STR:
        return False, None
    return True, value


def _reads_as_text(value: str) -> bool:
    allowed, read = _plain(value)
    return allowed and read == value and type(read) is str


def _value(node, name: str) -> Any:
    if isinstance(node, yaml.ScalarNode):
        if node.style:
            return node.value
        allowed, read = _plain(node.value)
        if not allowed:
            shown = repr(node.value) if node.value else "an empty value"
            raise RulesFileError(
                f"{_where(name, node)}: {shown} is ambiguous; quote it as "
                "text, or write null, true, false or a JSON number"
            )
        return read
    if isinstance(node, yaml.SequenceNode):
        return [_value(item, name) for item in node.value]
    result: dict[str, Any] = {}
    for key, item in node.value:
        if not isinstance(key, yaml.ScalarNode):
            raise RulesFileError(f"{_where(name, key)}: a key must be text")
        if key.value in result:
            raise RulesFileError(f"{_where(name, key)}: duplicate key {key.value!r}")
        result[key.value] = _value(item, name)
    return result


def _rules_node(text: str, name: str, loader):
    for event in yaml.parse(text, Loader=loader):
        if isinstance(event, yaml.AliasEvent) or getattr(event, "anchor", None):
            raise RulesFileError(f"{_where(name, event)}: anchors and aliases are not allowed")
        if getattr(event, "tag", None) is not None:
            raise RulesFileError(f"{_where(name, event)}: tags are not allowed")
    return yaml.compose(text, Loader=loader)


def loads(text: str, name: str = "<rules>") -> Any:
    """The JSON value one rules document holds."""
    try:
        # libyaml accepts tabs in some unquoted positions the existing Python
        # scanner refuses. Use that scanner for all tab-containing documents
        # so quoted/block tabs and plain-scalar refusals retain their semantics.
        loader = yaml.SafeLoader if "\t" in text else _RULES_LOADER
        try:
            node = _rules_node(text, name, loader)
        except yaml.YAMLError:
            if loader is yaml.SafeLoader:
                raise
            # libyaml is stricter about escaped surrogate code points. Preserve
            # the existing reader's acceptance; downstream UTF-8/digest checks
            # remain authoritative. Both paths apply the same event/node rules.
            node = _rules_node(text, name, yaml.SafeLoader)
    except yaml.YAMLError as error:
        raise RulesFileError(f"{name}: {error}") from error
    if node is None:
        raise RulesFileError(f"{name}: the file is empty")
    return _value(node, name)


def load(path: Path) -> Any:
    return loads(path.read_text(encoding="utf-8"), str(path))


class _Dumper(yaml.SafeDumper):
    def ignore_aliases(self, data: Any) -> bool:
        return True


def _represent_str(dumper: yaml.SafeDumper, value: str):
    return dumper.represent_scalar(_STR, value, style=None if _reads_as_text(value) else '"')


_Dumper.add_representer(str, _represent_str)


def dumps(value: Any) -> str:
    """YAML the loader reads back as exactly `value`."""
    return yaml.dump(value, Dumper=_Dumper, sort_keys=False, allow_unicode=True, width=88)


def contract(path: Path) -> Any:
    """A rules file as the engine reads with it: without its `pass` block, which says what the pass reads
    and is the planner's, so moving that between files changes no contract."""
    body = load(path)
    return {key: value for key, value in body.items() if key != "pass"} if isinstance(body, dict) else body


def source(name: str, root: Path | None = None, *, steps: bool = True) -> dict:
    """One source's document: `sources/<name>/source.yaml`, with its
    `quality.yaml` beside it when there is one."""
    return load_source(sources_root(root) / name / "source.yaml", steps=steps)


def load_source(path: Path, *, steps: bool = True) -> dict:
    """A source's Rules document. The feed's quality rule (company mastering
    ticket 22) is its own file and version label, and rides in each Dataset
    Contract it names as `quality`, so one approval and one digest cover the
    mapping and the checks that run with it, as `policy()` does for entity types."""
    from .shape import expand_source
    body = load(path)
    _name_providers(body, path.parent.parent / PROVIDERS)
    if steps:  # targets written in the one shape, as the steps the engine runs; a reader of another
        body = expand_source(body, path.parent)  # commit's file, which may write its targets differently, leaves them
    if isinstance(body, dict) and "mdm" in body:  # the section was named `mdm` until ticket 171
        raise RulesFileError(f"{path}: the `mdm` section is now `dataset_contracts` (ticket 171); rename it")
    if isinstance(body, dict) and "owner" in body:
        check_owner(body["owner"], path)
    quality_path = path.parent / "quality.yaml"
    if not quality_path.exists():
        return body
    quality = load(quality_path)
    if not isinstance(quality, dict) or set(quality) != {"version", "quality"} or not isinstance(quality["quality"], dict):
        raise RulesFileError(f"{quality_path}: holds version and quality only")
    for code, block in quality["quality"].items():
        if not isinstance(block, dict):
            raise RulesFileError(f"{quality_path}: {code} holds fixes and checks")
        contract = ((body.get("dataset_contracts") or {}).get(code) or {}).get("contract")
        if not isinstance(contract, dict):
            raise RulesFileError(f"{quality_path}: {code} is not a Dataset Contract in source.yaml")
        if "quality" in contract:
            raise RulesFileError(f"{path}: write quality in quality.yaml, not in the contract")
        contract["quality"] = {"version": quality["version"], **block}
    return body


OWNER = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")


def check_owner(value, path: Path) -> None:
    """A dataset's owner is a team, never a person: the rules are public, and a team outlives a person's move."""
    if not isinstance(value, str) or not OWNER.fullmatch(value) or len(value) > 64:
        raise RulesFileError(f"{path}: owner is a team name of lowercase letters, digits and hyphens, not {value!r}")


PROVIDERS = "providers.yaml"


def part_files(path: Path) -> list[Path]:
    """The files of a shared list: the core's `<name>.yaml` when present, then every `<name>.<ark>.yaml` beside it."""
    return ([path] if path.is_file() else []) + sorted(path.parent.glob(f"{path.stem}.*.yaml"))


def combined(path: Path) -> dict:
    """A shared list and each ark's part of it: `<name>.yaml` (the core's), then every `<name>.<ark>.yaml` beside it.
    A section of entries takes each part's entries, and an entry two parts name is refused; a list takes each part's
    items in turn; a setting two parts give must be equal. Neither present gives nothing."""
    body: dict = {}
    for part in part_files(path):
        value = load(part)
        if not isinstance(value, dict):
            raise RulesFileError(f"{part}: a part of {path.name} is not a mapping")
        for key, item in value.items():
            if key not in body:
                body[key] = copy.deepcopy(item)
            elif isinstance(body[key], dict) and isinstance(item, dict):
                if twice := sorted(set(body[key]) & set(item)):
                    raise RulesFileError(f"{part}: {key} names {twice[0]}, which another part of {path.name} names")
                body[key].update(copy.deepcopy(item))
            elif isinstance(body[key], list) and isinstance(item, list):
                body[key] += copy.deepcopy(item)
            elif body[key] != item:
                raise RulesFileError(f"{part}: {key} differs from another part of {path.name}")
    return body


def providers(path: Path) -> dict[str, dict]:
    """The providers `sources/providers.yaml` lists under `providers`: each one's hosts, and `identity: email` when its
    requests must carry a contact email. A host two providers list is refused: a host has one shared request rate."""
    entries = combined(path).get("providers") or {}
    owners = {}
    for name, entry in entries.items():
        if (not isinstance(entry, dict) or set(entry) - {"hosts", "identity"} or entry.get("identity", "email") != "email"
                or not isinstance(entry.get("hosts"), list) or not entry["hosts"]
                or any(not isinstance(host, str) or not host for host in entry["hosts"])):
            raise RulesFileError(f"{path}: provider {name} lists its hosts, and may say `identity: email`")
        for host in entry["hosts"]:
            if owners.setdefault(host, name) != name:
                raise RulesFileError(f"{path}: {host} is listed by providers {owners[host]} and {name}")
    return entries


def _name_providers(body, path: Path) -> None:
    """Each feed's `provider` name becomes that provider's entry, so the frozen feed holds the hosts it may reach."""
    feeds = ((body.get("acquisition") or {}).get("feeds") or {}) if isinstance(body, dict) else {}
    if any(isinstance(feed, dict) and "provider" in feed and not isinstance(feed["provider"], str) for feed in feeds.values()):
        raise RulesFileError(f"{path.parent}: a feed names its provider; its hosts are the provider's entry in {path.name}")
    named = [feed for feed in feeds.values() if isinstance(feed, dict) and isinstance(feed.get("provider"), str)]
    if not named:
        return
    known = providers(path)
    for feed in named:
        if feed["provider"] not in known:
            raise RulesFileError(f"{path}: no provider {feed['provider']}")
        feed["provider"] = {"name": feed["provider"], **known[feed["provider"]]}


def write_source(body: dict, folder: Path) -> None:
    """The reverse of `load_source`: the quality blocks go back to quality.yaml, and each feed names its provider."""
    import copy

    body = copy.deepcopy(body)
    for feed in ((body.get("acquisition") or {}).get("feeds") or {}).values():
        if isinstance(feed, dict) and isinstance(feed.get("provider"), dict):
            feed["provider"] = feed["provider"]["name"]
    blocks, versions = {}, set()
    for code, entry in (body.get("dataset_contracts") or {}).items():
        block = (entry.get("contract") or {}).pop("quality", None)
        if block is not None:
            versions.add(block.pop("version", None))
            blocks[code] = block
    # Refuse before writing anything, so a refused export leaves no half.
    if blocks and (len(versions) != 1 or not isinstance(next(iter(versions)), str)):
        raise RulesFileError("One source's contracts carry one named quality version")
    quality_path = folder / "quality.yaml"
    if not blocks and quality_path.exists():
        raise RulesFileError(f"{quality_path} is absent from this version; use an empty export folder")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "source.yaml").write_text(dumps(body), encoding="utf-8")
    if blocks:
        quality_path.write_text(dumps({"version": versions.pop(), "quality": blocks}), encoding="utf-8")


def identifiers(root: Path | None = None) -> dict[str, dict]:
    """The declared identifier types: `rules/identifiers/<name>.yaml`, by name."""
    folder = (root or ROOT) / "identifiers"
    return {path.stem: load(path) for path in sorted(folder.glob("*.yaml"))}


def copy_identifiers(root: Path) -> None:
    """Put the declared identifier types beside an export, so it runs on its
    own: they are formats and normalizers of the build, not stored versions."""
    if (Path(root) / "identifiers").resolve() == (ROOT / "identifiers").resolve():
        return
    (Path(root) / "identifiers").mkdir(parents=True, exist_ok=True)
    for path in sorted((ROOT / "identifiers").glob("*.yaml")):
        shutil.copyfile(path, Path(root) / "identifiers" / path.name)


def pipeline(name: str, root: Path | None = None) -> dict:
    """A platform job is a rules document like a source."""
    return load((root or ROOT) / "pipelines" / name / "pipeline.yaml")


def mdm_contract(source_name: str, source_code: str, root: Path | None = None) -> dict:
    """The Dataset Contract one source registers under `source_code`."""
    return source(source_name, root)["dataset_contracts"][source_code]["contract"]


# The policy's sections kept in one file each under `merge/`, loaded when the
# file exists and written back by `write_policy` (GoF consult, profiling ticket
# 02: the relationship types, then the reference pins, each grew this by hand).
POLICY_FILES = {
    # The reference data the rules read, pinned by RDM version and sha256
    # (profiling ticket 02).
    "reference_pins": "reference-pins.yaml",
    # Word lists more than one entity type's rules read, kept once (`_share_lists`).
    "lists": "lists.yaml",
    # The relationship types MDM masters: the RDM code set pinned under this name. None pinned masters no link.
    "relationships": "relationships.yaml",
}


LIST_ARGS = ("token_list", "suffix_list", "exclude_list", "values")


def _named(value) -> set[str]:
    """The lists a rules section names: each text a test's list argument holds, at any depth."""
    if isinstance(value, list):
        return set().union(*map(_named, value))
    if not isinstance(value, dict):
        return set()
    own = {value[arg] for arg in LIST_ARGS if isinstance(value.get(arg), str)}
    return own.union(*map(_named, value.values()))


def _share_lists(body: dict) -> None:
    """Each entity type takes the shared lists its rules name, into its own `lists` (the engine reads an entity type's lists only).
    An entity type that declares a list of a shared name is refused: two lists of one name drift apart."""
    shared = body.get("lists") or {}
    for name, entity_type in body["kinds"].items():
        own = entity_type.get("lists") or {}
        if clash := sorted(set(own) & set(shared)):
            raise RulesFileError(f"Entity type {name} declares the shared lists {clash}; take them from merge/lists.yaml")
        if taken := sorted(set(shared) & _named(entity_type.get("rules"))):
            entity_type["lists"] = own | {list_name: shared[list_name] for list_name in taken}


# A source's part of the Mastering Policy, kept in its own folder (`sources/<source>/merge.yaml`), by entity type: its rank
# for each dataset it fills the entity type with, the identifier contracts its datasets state, its rules and their activations.
SOURCE_POLICY = "merge.yaml"
SOURCE_PARTS = {"rank", "identifiers", "rules", "automatic"}
RANKING = "ranking.yaml"  # the install's own overrides of a rank: {entity type: {dataset: rank}}


def dataset_folders(sources: Path | None = None) -> dict[str, str]:
    """Each dataset code a source folder declares, and that folder's name."""
    sources = sources or sources_root()
    owners = {}
    for path in sorted(sources.glob("*/source.yaml")):
        for code in (load(path).get("dataset_contracts") or {}):
            owners[code] = path.parent.name
    return owners


def _assemble_sources(body: dict, root: Path) -> None:
    """Fill each entity type with its sources' parts: `defaults.sources` in rank order, each identifier contract's `sources`
    in rank order, the rules and `automatic_rules` source by source in rank order, each source's own in its order.
    Two datasets of one rank for an entity type are refused: the rank decides which value a golden record keeps."""
    sources = Path(root).parent / "sources"
    parts = {path.parent.name: load(path) for path in sorted(sources.glob(f"*/{SOURCE_POLICY}"))} if sources.is_dir() else {}
    if not parts:
        return
    owners = dataset_folders(sources)
    # An exported policy holds the parts alone; a rules folder with sources holds each part beside its source.yaml.
    exported = not owners
    if not exported and (strays := sorted(set(parts) - {path.parent.name for path in sources.glob("*/source.yaml")})):
        raise RulesFileError(f"sources/{strays[0]}/{SOURCE_POLICY} has no source.yaml beside it")
    overrides = load(root / RANKING) if (root / RANKING).exists() else {}
    automatic = list(body.get("automatic_rules") or [])
    for entity_type_name, entity_type in body["kinds"].items():
        ranks, held = {}, {}
        for folder, part in parts.items():
            section = part.get(entity_type_name)
            if section is None:
                continue
            if not isinstance(section, dict) or set(section) - SOURCE_PARTS or not isinstance(section.get("rank"), dict):
                raise RulesFileError(f"sources/{folder}/{SOURCE_POLICY} {entity_type_name} holds rank, identifiers, rules, automatic")
            for dataset, rank in section["rank"].items():
                if (not exported and owners.get(dataset) != folder) or type(rank) is not int:
                    raise RulesFileError(f"sources/{folder} ranks {dataset}, a dataset it does not declare, or not by a number")
                ranks[dataset] = (overrides.get(entity_type_name) or {}).get(dataset, rank)
            held[folder] = section
        if len(set(ranks.values())) != len(ranks):
            raise RulesFileError(f"Two datasets share a rank for entity type {entity_type_name}: {sorted(ranks.items(), key=lambda r: r[1])}")
        order = sorted(ranks, key=ranks.get)
        first = {folder: min(ranks[d] for d in section["rank"]) for folder, section in held.items()}
        entity_type.setdefault("defaults", {})["sources"] = order
        for contract in (entity_type.get("identifiers") or {}).values():
            contract["sources"] = []
        rules = list(entity_type.get("rules") or [])
        for folder in sorted(held, key=first.get):
            section = held[folder]
            for namespace, datasets in (section.get("identifiers") or {}).items():
                if namespace not in (entity_type.get("identifiers") or {}) or set(datasets) - set(section["rank"]):
                    raise RulesFileError(f"sources/{folder} states {namespace} for {entity_type_name}, a contract it cannot fill")
                entity_type["identifiers"][namespace]["sources"] += datasets
            for rule in section.get("rules") or []:
                if rule.get("source") not in section["rank"]:
                    raise RulesFileError(f"sources/{folder} holds rule {rule.get('rule_id')} of a dataset it does not rank")
                rules.append(rule)
            automatic += [{"kind": entity_type_name, **entry} for entry in section.get("automatic") or []]
        for contract in (entity_type.get("identifiers") or {}).values():
            contract["sources"].sort(key=ranks.get)
        entity_type["rules"] = rules
    body["automatic_rules"] = automatic


def _split_sources(body: dict, root: Path) -> dict:
    """The policy with each source's parts taken out (the reverse of `_assemble_sources`), written to
    `sources/<source>/merge.yaml` beside `root`; the folder of a dataset is the checkout's own."""
    entity_types = body.get("kinds") or {}
    if not any((entity_type.get("defaults") or {}).get("sources") for entity_type in entity_types.values() if isinstance(entity_type, dict)):
        return body
    owners = dataset_folders()

    def folder(dataset: str) -> str:
        # a dataset this checkout no longer declares goes to a folder of its own code, less its version
        return owners.get(dataset) or re.sub(r"\.v[0-9]+$", "", dataset)

    parts: dict[str, dict] = {}
    left = {}
    for entity_type_name, entity_type in entity_types.items():
        entity_type = copy.deepcopy(entity_type)
        order = entity_type["defaults"].pop("sources")
        for position, dataset in enumerate(order):
            section = parts.setdefault(folder(dataset), {}).setdefault(entity_type_name, {"rank": {}})
            section["rank"][dataset] = 10 * (position + 1)
        for namespace, contract in (entity_type.get("identifiers") or {}).items():
            for dataset in contract.pop("sources", []):
                if dataset not in order:
                    raise RulesFileError(f"Entity type {entity_type_name}: {namespace} names {dataset}, which the entity type does not rank")
                parts[folder(dataset)][entity_type_name].setdefault("identifiers", {}).setdefault(namespace, []).append(dataset)
        for rule in entity_type.pop("rules", []):
            if rule.get("source") not in order:
                raise RulesFileError(f"Entity type {entity_type_name}: rule {rule.get('rule_id')} is of a dataset the entity type does not rank")
            parts[folder(rule["source"])][entity_type_name].setdefault("rules", []).append(rule)
        left[entity_type_name] = entity_type
    for entry in body.get("automatic_rules") or []:
        rule = next((r for r in (entity_types.get(entry.get("kind")) or {}).get("rules", []) if r["rule_id"] == entry.get("rule_id")), None)
        if rule is None:
            raise RulesFileError(f"automatic_rules names {entry.get('rule_id')}, which no rule of entity type {entry.get('kind')} is")
        section = parts[folder(rule["source"])][entry["kind"]]
        section.setdefault("automatic", []).append({k: v for k, v in entry.items() if k != "kind"})
    sources = Path(root).parent / "sources"
    for folder, part in parts.items():
        path = sources / folder / SOURCE_POLICY
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dumps(part), encoding="utf-8")
    return {k: v for k, v in body.items() if k != "automatic_rules"} | {"kinds": left}


def _unshare_lists(body: dict) -> dict:
    """The policy with each kind's shared lists left in `lists` alone, as the files keep them."""
    shared = body.get("lists") or {}
    entity_types = {name: entity_type | {"lists": {k: v for k, v in entity_type["lists"].items() if k not in shared}}
             if isinstance(entity_type, dict) and entity_type.get("lists") else entity_type for name, entity_type in (body.get("kinds") or {}).items()}
    return body | {"kinds": entity_types} if "kinds" in body else body


def policy(root: Path | None = None) -> dict:
    """The Mastering Policy: `merge/policy.yaml`, one file per entity type, and the
    sections in POLICY_FILES: the relationship types and the pins of the
    reference data its rules read (each an RDM code set version and its
    sha256), so the policy's digest covers that data (a new version is a new
    pin, so a new policy). Until profiling ticket 02 the tables themselves were
    embedded, as `reference`."""
    root = root or ROOT
    body = load(root / "merge" / "policy.yaml")
    body["kinds"] = {path.stem: load(path) for path in sorted((root / "merge" / "entity_types").glob("*.yaml"))}
    for key, name in POLICY_FILES.items():
        if section := combined(root / "merge" / name):
            body[key] = section
    _assemble_sources(body, root)
    _share_lists(body)
    return body


def write_policy(body: dict, root: Path) -> None:
    """Export the one stored policy into the existing authoring layout: the
    reverse of `policy()`, so entity types and each POLICY_FILES section go back to
    their own files. A policy stored before profiling ticket 02 embedded its
    reference tables (`reference`); those go back to `reference/<name>.yaml`,
    and only such a body checks that folder (today it also holds tables the
    policy no longer embeds)."""
    body = _unshare_lists(_split_sources(body, root))
    split = {"kinds": root / "merge" / "entity_types"}
    if "reference" in body:
        split["reference"] = root / "reference"
    for key, folder in split.items():
        entries = body.get(key, {})
        if not isinstance(entries, dict) or any(not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_.-]*", name) for name in entries):
            raise RulesFileError(f"Policy {key} must be path-safe identifiers")
        if {p.stem for p in folder.glob("*.yaml")} - set(entries):
            raise RulesFileError(f"Output folder has {key} absent from this version; use an empty export folder")
    (root / "merge").mkdir(parents=True, exist_ok=True)
    (root / "merge" / "policy.yaml").write_text(
        dumps({k: v for k, v in body.items() if k not in split and k not in POLICY_FILES}), encoding="utf-8")
    for key, name in POLICY_FILES.items():
        path = root / "merge" / name
        arks = [part for part in part_files(path) if part != path]
        if key in body and arks:
            # the arks' parts hold the section: an export leaves them as they are, or refuses other values
            if combined(path) != body[key]:
                raise RulesFileError(f"Output folder's arks hold another {key}; use an empty export folder")
        elif key in body:
            path.write_text(dumps(body[key]), encoding="utf-8")
        elif path.exists() or arks:
            raise RulesFileError(f"Output folder has {key} absent from this version; use an empty export folder")
    for key, folder in split.items():
        folder.mkdir(parents=True, exist_ok=True)
        for name, value in body.get(key, {}).items():
            (folder / f"{name}.yaml").write_text(dumps(value), encoding="utf-8")
    # The pinned versions' published files, so the export reads on its own.
    for pin in (body.get("reference_pins") or {}).values():
        relative = Path("reference") / "published" / pin["code_set"] / str(pin["version"])
        if (root / relative).resolve() == (ROOT / relative).resolve():
            continue
        if not (ROOT / relative / "canonical.jsonl").exists():
            raise RulesFileError(f"The pinned reference data {pin['code_set']} {pin['version']} is not published here")
        (root / relative).mkdir(parents=True, exist_ok=True)
        for name in ("canonical.jsonl", "pin.json"):
            if (ROOT / relative / name).exists():
                shutil.copyfile(ROOT / relative / name, root / relative / name)


def reference(name: str, root: Path | None = None) -> dict:
    """A reference table rules and readers share: `reference/<name>.yaml`."""
    return load((root or ROOT) / "reference" / f"{name}.yaml")


def reference_pin(name: str, root: Path | None = None) -> dict:
    """The Mastering Policy's pin of the reference data named `name`:
    `{code_set, version, sha256}` from `merge/reference-pins.yaml` and each ark's part of it."""
    root = root or ROOT
    pin = combined(root / "merge" / POLICY_FILES["reference_pins"]).get(name)
    if pin is None:
        raise RulesFileError(f"The Mastering Policy pins no reference data named {name}")
    return pin


def pinned_reference(name: str, root: Path | None = None) -> list[dict]:
    """The codes of the reference data the Mastering Policy pins under `name`:
    its published canonical form, refused unless its sha256 is the pin. Each
    code carries its `labels` and `crosswalk` as lists ([to_set, to_version,
    to_code, match_type]), as RDM publishes them (docs/specs/rdm/spec.md §4)."""
    return published_reference(reference_pin(name, root), root)


def published_reference(pin: dict, root: Path | None = None) -> list[dict]:
    """The codes of one pinned RDM code set version (`{code_set, version,
    sha256}`, as a policy holds it), refused unless its sha256 is the pin."""
    import hashlib
    import json

    root = root or ROOT
    path = root / "reference" / "published" / pin["code_set"] / str(pin["version"]) / "canonical.jsonl"
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != pin["sha256"]:
        raise RulesFileError(f"Reference data {pin['code_set']} {pin['version']} differs from its pinned sha256")
    return [json.loads(line) for line in data.decode("utf-8").splitlines()]


def _write_plain(body: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dumps(body), encoding="utf-8")


# How each Rules document kind is read from, and written back to, its
# authoring files, given the path of its main file (`<source>/source.yaml`,
# `<pipeline>/pipeline.yaml`, `merge/policy.yaml`). Every reader and writer
# of documents uses this table, so a kind whose layout splits (merge into
# entity types and reference tables; source into source and quality) changes here
# only.
LAYOUT = {
    "source": (load_source, lambda body, path: write_source(body, path.parent)),
    "pipeline": (load, _write_plain),
    "merge": (lambda path: policy(path.parents[1]), lambda body, path: write_policy(body, path.parents[1])),
}


def source_entity_types(body: dict) -> dict[str, dict]:
    """Where each Dataset Contract of a source gets its records' entity type (mastering step 1, settled as a record
    arrives): `fixed` (the contract names one entity type), `rule` (a classification rule decides) or `source_field` (the
    source's own category field, mapped by `kind_values`). A contract that states none is refused: no record of it
    could be given its one entity type."""
    found = {}
    for code, spec in (body.get("dataset_contracts") or {}).items():
        adapter = (spec.get("contract") or {}).get("adapter") or {}
        if adapter.get("kind"):
            found[code] = {"origin": "fixed", "types": [adapter["kind"]]}
        elif adapter.get("classification"):
            found[code] = {"origin": "rule", "types": [adapter["classification"]["kind"]],
                           "rule_id": adapter["classification"].get("rule_id")}
        elif adapter.get("kind_field") and adapter.get("kind_values"):
            found[code] = {"origin": "source_field", "types": sorted(set(adapter["kind_values"].values())),
                           "field": adapter["kind_field"]}
        else:
            raise RulesFileError(f"Dataset Contract {code} states no entity type: give it `kind`, a `classification` "
                                 "rule or a `kind_field` with `kind_values`")
    return found


def check_document(kind: str, body: dict) -> None:
    """Refuse a rules document that cannot run as it stands: the one list of
    checks a run and `rules check` share. The body holds JSON values only (a
    loaded file always does; a body built in code may not); a source's Bookkeeping
    targets and acquisition hold; the merge rules pass `check_policy`."""
    if loads(dumps(body)) != body:
        raise RulesFileError("The document holds a value that is not JSON (a tuple, a number as a key)")
    if kind == "source":
        from bezalel.bookkeeping.clean.config import validate

        source_entity_types(body)

        for target in ((body.get("bookkeeping") or {}).get("targets") or {}):
            validate(body, target)
        if "acquisition" in body:
            from bezalel.rules.acquisition_authority import acquisition

            acquisition(body)
    elif kind == "merge":
        from bezalel.mdm.activation import check_policy

        check_policy(body)


def documents(root: Path | None = None) -> list[tuple[str, str, Path]]:
    """Every rules document under the root: (kind, name, path)."""
    root = root or ROOT
    found = [(kind, path.parent.name, path)
             for kind, folder, filename in (("source", sources_root(root), "source.yaml"),
                                            ("pipeline", root / "pipelines", "pipeline.yaml"))
             for path in sorted(folder.glob(f"*/{filename}"))]
    if (root / "merge/policy.yaml").exists():
        found.append(("merge", "platform", root / "merge/policy.yaml"))
    return found


def check(names: list[str] | None = None, root: Path | None = None) -> dict:
    """Each rules file loaded and checked as a run checks it, offline: `ok`, or the
    reason it is refused. Named sources only, when names are given. A loader's message
    can quote a private YAML line, so its refusal names the error's kind and the file only."""
    from bezalel.control_contract import Blocked
    from bezalel.mdm.store import Conflict

    results = {}
    for kind, name, path in documents(root):
        if names and (kind != "source" or name not in names):
            continue
        try:
            body = LAYOUT[kind][0](path)
            check_document(kind, body)
            if kind == "source":
                from . import certified

                if reasons := certified.refusals(body, path.parent, root or ROOT):
                    raise RulesFileError("; ".join(reasons))
            results[f"{kind}:{name}"] = "ok"
        except RulesFileError as error:
            results[f"{kind}:{name}"] = f"refused ({type(error).__name__}): {path}"
        except (Blocked, Conflict) as error:  # the engine's own fixed words, never a file's line
            results[f"{kind}:{name}"] = f"refused ({type(error).__name__}): {error}: {path}"
    missing = sorted(set(names or ()) - {key.split(":", 1)[1] for key in results if key.startswith("source:")})
    for name in missing:
        results[f"source:{name}"] = f"refused (missing): no {sources_root(root)}/{name}/source.yaml"
    results.update(check_builds(names, root))
    return results


def check_builds(names: list[str] | None = None, root: Path | None = None) -> dict:
    """Each silver spec file that declares a build, checked by the engine against the spec files of the tables it
    reads, as registering it checks it against their registered specs: `silver:<table>` is `ok`, or the reason."""
    from bezalel.control_contract import Blocked
    from bezalel.silver_writer import derived
    from bezalel.silver_writer.cli import spec_file

    specs, results = {}, {}
    for path in sorted(sources_root(root or ROOT).glob("*/silver-*.yaml")):
        try:
            spec = spec_file(path, None)
        except (RulesFileError, Blocked) as error:  # the file's own words stay out: its kind and path only
            if not names or path.parent.name in names:
                results[f"silver:{path.name}"] = f"refused ({type(error).__name__}): {path}"
            continue
        specs[spec["table"]] = (path, spec)
    for table, (path, spec) in specs.items():
        if not spec.get("build") or (names and path.parent.name not in names):
            continue
        try:
            derived.check(spec, lambda name: specs.get(name, (None, None))[1])
            results[f"silver:{table}"] = "ok"
        except Blocked as error:
            results[f"silver:{table}"] = f"refused (Blocked): {error}: {path}"
    return results
