"""The Mapping Document: a spreadsheet generated from the rules (rules skill
ticket 11).

One workbook per source that feeds MDM (`sources/<source>/MAPPING.xlsx`)
and one per entity type (`rules/merge/entity_types/<kind>.xlsx`). Every sheet but Notes is
generated from the rules; stewards change it, `diff` prints what they
changed, cell by cell, and Claude turns that into the rules. The Notes sheet
is the stewards' own and is kept as written when the workbook is regenerated.
`check` fails when a workbook differs from what its rules generate, so the
two cannot drift.

Operator, 2026-09-28: "Initially, machine-generated must be able to edit and
update by stewards in an easily understandable way for humans".
"""

from __future__ import annotations

import difflib
import io
import json
import re
import zipfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from . import files

NOTES = "Notes"
NOTES_HEADER = ["Note", "About", "Who", "When"]
MAX_LISTED = 12  # longer lists show as a count, and the rules file holds them
# A fixed save time, so a workbook regenerated from unchanged rules is the same file.
SAVED_AT = datetime(2026, 1, 1)
_STAMP = SAVED_AT.strftime("%Y-%m-%dT%H:%M:%SZ").encode()

HOW_TO_CHANGE = (
    "Generated from the rules. To change a rule, change its cell here, then run "
    "`bezalel rules mapdoc diff`; Claude turns the change into the rules, "
    "and it acts only once its rules version is approved. Write your own notes on "
    "the Notes sheet: they are kept."
)

# A link's own rules (adapters._link): each sets the record aside with its
# reason, the spreadsheet's Path column.
LINK_RULES = {
    "ends": "Sets the record aside when the link names no end",
    "interval": "Sets the record aside when the link has no start, or ends before it starts",
    "status": "Sets the record aside when the status is not allowed, or needs an end it lacks",
}

# What each data quality fix and test does, in plain words. A test holds every
# name in quality.CHECKS and quality.FIXES here.
QUALITY_WORDS = {
    "blank_values@1": "Empties a value the source writes wrongly: {values}",
    "name_state_marker@1": "Fills an empty {target} from the US state tag at the end of the name (\"/DE\")",
    "standardize_address@1": "Keeps a copy for matching only: upper case, USPS street words, no suite, 5-digit ZIP",
    "present@1": "The value is filled",
    "in_set@1": "The value is one of: {values}",
    "pattern@1": "The value matches {regex}",
    "identifier_check_digit@1": "The {identifier} check digit passes",
    "placeholder@1": "The value is not a placeholder: {values}",
    "registered_agent_address@1": "The address is not a registered agent's: {markers}",
    "in_reference@1": "The value is in the reference table {table}",
    "in_hierarchy@1": "The value's parent in the reference hierarchy {table} is {field}",
}
ON_FAIL_WORDS = {
    "exception": "Exception: the record never merges and never stops the run; fix or ignore it",
    "withhold": "Withheld: kept on the record, never used to match",
    "flag": "Counted only",
}
# What each matching and classification condition checks, in plain words.
CONDITION_WORDS = {
    "field_in_set@1": "{field} is one of: {values}",
    "fields_all_empty@1": "{fields} is empty",
    "token_match@1": "{field} holds {count} of the words of the list {token_list}",
    "token_match@2": "{field} holds {count} of the words of the list {token_list}",
    "name_shape@1": "{field} is shaped like a person's name: {min_tokens} to {max_tokens} words, "
                    "no digits or forbidden characters (suffixes from {suffix_list} allowed)",
    "values_overlap@1": "{field} holds {count} of the list {values}",
    "values_within@1": "{field} holds only values of the list {values}",
    "evidence_present@1": "The record has {document}",
    "waterfall_pass@1": "Pass {pass}: the names are equal, legal form kept (GLEIF's other names count), and, "
                      "of what earlier passes left, exactly one SEC company and one GLEIF entity agree on "
                      "{compare}. An address more than {over_shared} entities share counts by its country only. "
                      "Refused flags: {refused_flags}",
    "right_record_eligible@1": "The matched record is {categories}, {entity_statuses}, and not "
                               "{refused_registration_statuses}",
    "holds_no_other_identifier@1": "The {holder} holds no other value of the identifier this rule matches",
    "identifier_match@1": "The record's {namespace} is the one a {holder} holds",
    "identifier_cardinality@1": "Exactly one {holder} holds that {namespace}, or none",
}


def _text(value: Any) -> str:
    """One cell's text: every generated cell is text, so it reads back the same.
    A list longer than MAX_LISTED shows as a count."""
    if value is None:
        return ""
    if isinstance(value, list):
        if len(value) > MAX_LISTED:
            return f"{len(value)} values (see the rules file)"
        return ", ".join(_text(v) for v in value)
    if isinstance(value, dict):
        return "; ".join(f"{k}: {_text(v)}" for k, v in value.items())
    return str(value)


def words(table: dict, name: str, args: dict) -> str:
    """Plain words for a named test, fix or condition; its code if it has none."""
    template = table.get(name)
    if template is None:
        return f"{name} {_text(args)}".strip()
    return template.format_map(defaultdict(str, {k: _text(v) for k, v in (args or {}).items()}))


MAPPED = "adapter.reading.read.tables.mapped.columns"  # where a contract's reading states its values


def mapped(adapter: dict, section: str) -> dict[str, dict]:
    """MDM field (or matching value) -> its expression, as the contract's
    reading states it: `section` is the reading's `fields` or `matching`
    column."""
    columns = (((adapter.get("reading") or {}).get("read") or {}).get("tables") or {}).get("mapped") or {}
    return (((columns.get("columns") or {}).get(section) or {}).get("object") or {}).get("fields") or {}


def paths(spec: Any) -> list[tuple[str, str]]:
    """(part, source path) for one mapped expression: a value's path, a
    list's path joined into lines, or each part of an object (an address)."""
    if "object" in spec:
        return [(part, path) for part, child in (spec["object"].get("fields") or {}).items()
                for _, path in paths(child)]
    if "join" in spec:
        return [("", f"{spec['join'].get('path')} (lines)")]
    if set(spec) == {"value"}:
        return [("", _text(spec["value"].get("path")))]
    # A field computed another way has no one source path to show; say so
    # rather than print a wrong one.
    raise ValueError(f"The workbook cannot show a source path for {sorted(spec)}")


def critical_elements(block: dict) -> list[tuple[int, str, str]]:
    """A dataset's critical data elements: (the check's index, the MDM field,
    the test in plain words) for each check whose failure makes the record
    an exception, never merged."""
    return [(i, _text(check.get("value")).removeprefix("fields."),
             words(QUALITY_WORDS, check.get("test"), check.get("args") or {}))
            for i, check in enumerate(block.get("dq_checks") or []) if check.get("on_fail") == "exception"]


def _entity_type_of(adapter: dict) -> str:
    if adapter.get("kind"):
        return adapter["kind"]
    if adapter.get("kind_values"):
        return "by category: " + _text(adapter["kind_values"])
    return _text((adapter.get("classification") or {}).get("kind"))


def winners(policy: dict, root: Path, sources: dict[Path, dict] | None = None) -> dict[str, dict[str, tuple[list[str], list[str]]]]:
    """entity type -> MDM field -> (the datasets that fill it, first wins; the sheet
    row: those datasets, the winner, which rule orders them, its path), as
    the merge engine picks a winner
    (`survivorship._select_values`): a field with its own rule
    (`fields.<name>`) takes the entity type's `defaults` and changes any part of
    it, its source order included; every other field takes the default."""
    if sources is None:
        sources = {path: files.load_source(path) for path in sorted(files.sources_root(root).glob("*/source.yaml"))}
    filled: dict[str, set] = defaultdict(set)
    for body in sources.values():
        for code, entry in (body.get("dataset_contracts") or {}).items():
            for field in mapped((entry.get("contract") or {}).get("adapter") or {}, "fields"):
                filled[field].add(code)
    found: dict[str, dict] = {}
    for entity_type, rules in (policy.get("kinds") or {}).items():
        defaults = rules.get("defaults") or {}
        own = rules.get("fields") or {}
        found[entity_type] = {}
        for field in sorted(set(filled) | set(own)):
            rule = {**defaults, **own.get(field, {})}
            order = rule.get("sources") or []
            sources = [c for c in order if c in filled.get(field, set())]
            if not sources and field not in own:
                continue  # no source of this entity type fills it
            if field in own:
                extra = {k: v for k, v in own[field].items() if k != "sources"}
                which = "Its own rule" + (f" ({_text(extra)})" if extra else "")
                at = f"merge/entity_types/{entity_type}.yaml fields.{field}"
                if "sources" not in own[field]:  # its order is still the entity type's
                    which += ", order from the sources' rank"
                    at += f"; each source's merge.yaml {entity_type}.rank"
            else:
                which, at = "Sources' rank", f"each source's merge.yaml {entity_type}.rank"
            found[entity_type][field] = (sources, [_text(sources), sources[0] if sources else "", which, at])
    return found


# --- a source's workbook ----------------------------------------------------------

def custom_parsing(read: dict) -> list[list[str]]:
    """Each declared custom expression, including nested inputs, at its rules path."""
    rows = [["Step", "Rules path", "Input expression"]]

    def walk(value, path):
        if isinstance(value, dict):
            custom = value.get("custom")
            if isinstance(custom, dict):
                rows.append([str(custom.get("step", "")), f"{path}.custom",
                             json.dumps(custom.get("inputs", {}), sort_keys=True)])
            for key, child in value.items():
                walk(child, f"{path}.{key}")
        elif isinstance(value, list):
            for index, child in enumerate(value):
                walk(child, f"{path}[{index}]")

    walk(read, "read")
    return rows


def _source_sheets(name: str, body: dict, policy: dict, root: Path,
                   by_entity_type: dict | None = None) -> dict[str, list[list[str]]]:
    about = [["What", "Value"], ["How to change this", HOW_TO_CHANGE], ["Source", name],
             ["Captured files (bronze family)", _text((body.get("bronze") or {}).get("family"))]]
    fields = [["Dataset", "MDM field", "Part", "Source path", "Used for", "Rules path"]]
    identifiers = [["Dataset", "Identifier", "Source path", "Format", "Joins records into one",
                    "Can it change", "Rules path"]]
    critical = [["Dataset", "MDM field", "Test", "When it fails", "Rules path"]]
    quality = [["Dataset", "Id", "Fix or check", "What it does", "Reads", "When it fails", "Rules path"]]
    wins = [["Entity type", "MDM field", "Filled by, first wins", "Winner", "Rule", "Rules path"]]
    from bezalel.mdm.activation import binding_namespaces

    def joins(code: str) -> set[str]:
        """The identifiers a matching rule joins this dataset's records on: a
        binding rule for its source (or for any source) names them."""
        return {n for block in (policy.get("kinds") or {}).values() for rule in block.get("rules") or []
                if rule.get("family") == "binding" and rule.get("source") in (None, code)
                for n in binding_namespaces(rule)}

    if by_entity_type is None:
        by_entity_type = winners(policy, root)
    for code, entry in (body.get("dataset_contracts") or {}).items():
        contract = entry.get("contract") or {}
        adapter = contract.get("adapter") or {}
        at = f"mdm.{code}.contract"
        about += [
            [f"{code}: provider", _text(contract.get("provider"))],
            [f"{code}: entity type", _entity_type_of(adapter)],
            [f"{code}: one record is", _text(contract.get("record_key"))],
            [f"{code}: one publication is", _text(contract.get("publication_key"))],
            [f"{code}: a file covers", _text(contract.get("completeness") or contract.get("semantics"))],
            [f"{code}: set aside without stopping the run", _text(contract.get("nonblocking_deferred_reasons"))],
        ]
        for section, used_for in (("fields", "MDM field"), ("matching", "Matching only")):
            for field, spec in mapped(adapter, section).items():
                for part, path in paths(spec):
                    fields.append([code, field, part, path, used_for, f"{at}.{MAPPED}.{section}.object.fields.{field}"])
        for relationship in adapter.get("relationships") or []:
            kinds = relationship.get("type") or _text(list((relationship.get("type_values") or {}).values()))
            if relationship.get("source_key"):  # the link starts at another record
                fields.append([code, f"relationship {kinds}", "from", _text(relationship.get("source_key")),
                               f"Link from {_text(relationship.get('source_source'))}",
                               f"{at}.adapter.relationships"])
            fields.append([code, f"relationship {kinds}", "to", _text(relationship.get("target_key")),
                           f"Link to {_text(relationship.get('target_source'))}", f"{at}.adapter.relationships"])
            if relationship.get("each"):  # one link per item of a list
                fields.append([code, f"relationship {kinds}", "each", _text(relationship["each"]),
                               "One link per item (item.)", f"{at}.adapter.relationships"])
            for rule, says in LINK_RULES.items():  # what sets the record aside, and its reason
                if rule in relationship:
                    fields.append([code, f"relationship {kinds}", rule, _text(relationship[rule].get("reason")),
                                   says, f"{at}.adapter.relationships"])
            for name, look in (relationship.get("find") or {}).items():  # the matching item of another list
                # A value read from the record is marked apart from a fixed one.
                where = "; ".join(f"{path} = " + (f"the value at {_text(want.get('path'))}" if isinstance(want, dict)
                                                  else _text(want))
                                  for path, want in (look.get("where") or {}).items())
                fields.append([code, f"relationship {kinds}", name, _text(look.get("in")),
                               f"The first item where {where} ({name}.)", f"{at}.adapter.relationships"])
        formats = adapter.get("identifier_formats") or {}
        for ident, path in (adapter.get("identifiers") or {}).items():
            identifiers.append([code, ident, _text(path), _text(formats.get(ident)),
                                "Yes" if ident in joins(code) else "No: lookup only",
                                "Only with a new dataset code", f"{at}.adapter.identifiers.{ident}"])
        block = contract.get("quality") or {}
        for i, fix in enumerate(block.get("fixes") or []):
            args = fix.get("args") or {}
            quality.append([code, _text(fix.get("id")), "Fix", words(QUALITY_WORDS, fix.get("fix"), args),
                            _text(args.get("field") or args.get("name")), "", f"quality.{code}.fixes[{i}]"])
        for i, check in enumerate(block.get("dq_checks") or []):
            args = check.get("args") or {}
            fails = ON_FAIL_WORDS.get(check.get("on_fail"), _text(check.get("on_fail")))
            quality.append([code, _text(check.get("id")), "Check", words(QUALITY_WORDS, check.get("test"), args),
                            _text(check.get("value")), fails, f"quality.{code}.dq_checks[{i}]"])
        for i, field, test in critical_elements(block):
            critical.append([code, field, test, ON_FAIL_WORDS["exception"], f"quality.{code}.dq_checks[{i}]"])
        for entity_type, by_field in by_entity_type.items():
            for field, (sources, row) in by_field.items():
                if code in sources:
                    wins.append([entity_type, field, *row])
    declared_steps = custom_parsing(body.get("read") or {})
    extra = {"Custom Parsing": declared_steps} if len(declared_steps) > 1 else {}
    return {**extra, "Source": about, "Fields": fields, "Identifiers": identifiers,
            "Critical data elements": critical, "Data quality": quality, "Who wins": wins}


# --- an entity type's workbook --------------------------------------------------------------

def _compare(parts: list | None) -> str:
    """A waterfall pass's address parts in words: none listed is the country
    alone; none at all is the name alone."""
    if parts is None:
        return "the name alone"
    return "the country" + "".join(f", {' or '.join(p) if isinstance(p, list) else p}" for p in parts)


def _count(args: dict) -> str:
    """A condition's bounds in words: a floor, a ceiling, or both; a ceiling of
    0 is none, and a floor of 0 is no floor."""
    low, high = args.get("min_count") or 0, args.get("max_count")
    if high is None:
        return f"at least {low}"
    if high == 0:
        return "none"
    if low == high:
        return f"exactly {high}"
    return f"at least {low} and at most {high}" if low else f"at most {high}"


def _conditions(items: list[dict], entity_type: str) -> str:
    def args(w: dict) -> dict:
        found = {**(w.get("args") or {}), "holder": entity_type.replace("_", " ").capitalize()}
        if "namespace" in found:  # an identifier, as the business writes it: CIK, LEI
            found = {**found, "namespace": str(found["namespace"]).upper()}
        if "min_count" in found or "max_count" in found:
            found = {**found, "count": _count(found)}
        if found.get("exclude_list"):  # words of the list that do not count
            found = {**found, "token_list": f"{found['token_list']} (not counting {found['exclude_list']})"}
        if w.get("primitive") != "waterfall_pass@1":
            return found
        return {**found, "compare": _compare(found.get("compare")), "refused_flags": found.get("refused_flags") or "none"}

    def condition(w: dict) -> str:
        text = words(CONDITION_WORDS, w.get("primitive"), args(w))
        return f"NOT ({text})" if w.get("negate") else text

    return "; and ".join(condition(w) for w in items)


QUOTED_WORDS = ("the record states, as {cross_reference}, the identifier that is the other record's key; and both records have the same "
                "name ({key}); and each record's master holds that name in another of its records, where it has any, not counting those "
                "with the record's own {identifier}; and no "
                "identifier that takes one value has two; and the first master's records state only one {cross_reference} under its own name. "
                "Then the two masters merge")
QUOTED_OTHERWISE = ("review by a data steward; two values of the stated identifier are two masters, and a pair a steward split stays "
                    "split, both without a review")
GUARD_WORDS = ("; and that {holder} holds no record of {sources} under another name ({key}); where it does, the record does not join by "
               "this identifier")


def _entity_type_sheets(entity_type: str, rules: dict, by_field: dict[str, list[str]]) -> dict[str, list[list[str]]]:
    """`by_field`: this kind's rows from `winners`."""
    preferred = [["Rank (1 wins)", "Dataset", "Rules path"]]
    owners = files.dataset_folders()
    for i, code in enumerate((rules.get("defaults") or {}).get("sources") or []):
        preferred.append([str(i + 1), _text(code), f"sources/{owners.get(code, code)}/merge.yaml {entity_type}.rank"])
    per_field = [["MDM field", "Filled by, first wins", "Winner", "Rule", "Rules path"]]
    for field, (_, row) in by_field.items():
        per_field.append([field, *row])
    classification = [["Rule", "Version", "Dataset", "Step", "Verdict", "Probably", "When", "Rules path"]]
    matching = [["Order", "Rule", "Version", "Links", "To", "Every one of these must hold", "If nothing matches",
                 "Rules path"]]
    order = 0
    for i, rule in enumerate(rules.get("rules") or []):
        at = f"sources/{owners.get(rule.get('source'), rule.get('source'))}/merge.yaml {entity_type}.rules"
        if rule.get("family") == "classification":
            for j, step in enumerate(rule.get("steps") or []):
                when = "Otherwise" if step.get("otherwise") else _conditions(step.get("when") or [], entity_type)
                classification.append([_text(rule.get("rule_id")), _text(rule.get("version")),
                                       _text(rule.get("source")), _text(step.get("step")),
                                       _text(step.get("verdict")), _text(step.get("probable_kind")), when,
                                       f"{at}.steps[{j}]"])
        else:
            order += 1
            must_hold, otherwise = _conditions(rule.get("when") or [], entity_type), _text(rule.get("on_no_match"))
            if rule.get("family") == "quoted_identifier":
                must_hold, otherwise = QUOTED_WORDS.format(**rule), QUOTED_OTHERWISE
            if guard := rule.get("name_guard"):
                must_hold += GUARD_WORDS.format(holder=entity_type.replace("_", " ").capitalize(),
                                                sources=" or ".join(guard["sources"]), key=guard["key"])
            matching.append([str(order), _text(rule.get("rule_id")), _text(rule.get("version")),
                             _text(rule.get("source")), _text(rule.get("holder_source")),
                             must_hold, otherwise, at])
    about = [["What", "Value"], ["How to change this", HOW_TO_CHANGE], ["Entity type", entity_type],
             ["Rules version", _text(rules.get("version"))]]
    return {"Entity type": about, "Preferred sources": preferred, "Who wins each field": per_field,
            "Classification": classification, "Matching rules": matching}


# --- which workbooks there are ------------------------------------------------------

def comment_notes(*paths: Path) -> list[list[str]]:
    """The decisions written as comments in rules files, one note per comment
    block, naming the key it sits above. A new workbook starts its Notes
    sheet with them: a rules export drops comments, a workbook keeps them."""
    notes = []
    for path in paths:
        if not path.exists():
            continue
        block: list[str] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            text = line.strip()
            if text.startswith("#"):
                block.append(text.lstrip("#").strip())
            elif block and text:
                about = text.split(":", 1)[0].lstrip("- ").strip()
                notes.append([" ".join(b for b in block if b), f"{path.name}: {about}",
                              "rules file comment", ""])
                block = []
    return notes


def pipeline_sheets(body: dict) -> dict[str, list[list[str]]]:
    """Declared control targets and tasks, without implying they are active."""
    targets = [["Target", "Run checks", "Lease seconds", "Heartbeat seconds", "Rules path"]]
    steps = [["Target", "Step", "Operation", "Requires", "Key", "Leases", "Checks", "Rules path"]]
    for name, target in sorted(((body.get("bookkeeping") or {}).get("targets") or {}).items()):
        where = f"bookkeeping.targets.{name}"
        targets.append([name, _text(target.get("checks")), _text(target.get("lease_seconds")),
                        _text(target.get("heartbeat_seconds")), where])
        for index, step in enumerate(target.get("steps") or []):
            steps.append([name, step["name"], step["operation"], _text(step.get("requires")),
                          _text(step.get("key")), _text(step.get("leases")), _text(step.get("checks")),
                          f"{where}.steps[{index}]"])
    return {"Pipeline targets": targets, "Pipeline steps": steps}


def relationship_rows(root: Path, policy: dict) -> list[dict]:
    """Read the policy's own immutable relationship reference, checking its hash."""
    section = policy.get("relationships")
    return files.pinned_reference(section["pin"], root) if section else []


def relationship_sheets(rows: list[dict]) -> dict[str, list[list[str]]]:
    types = [["Type", "Meaning", "From entity types", "To entity types", "Properties"]]
    capacities = [["Capacity", "Relationship type", "Meaning", "Properties"]]
    for row in sorted(rows, key=lambda r: r["code"]):
        props = row.get("properties") or {}
        if row.get("parent_code") is None:
            types.append([row["code"], row.get("definition") or row["label"],
                          _text(props.get("from")), _text(props.get("to")), _text(props)])
        else:
            capacities.append([row["code"], row["parent_code"], row["label"], _text(props)])
    return {"Relationship types": types, "Capacities": capacities}


def documents(root: Path | None = None) -> dict[Path, tuple[str, dict[str, list[list[str]]], list[Path]]]:
    """Every Mapping Document the rules under `root` generate, by path: the
    source or entity type it describes, its sheets, and the rules files behind it."""
    root = root or files.ROOT
    policy = files.policy(root)
    sources = {path: files.load_source(path) for path in sorted(files.sources_root(root).glob("*/source.yaml"))}
    by_entity_type = winners(policy, root, sources)
    found: dict[Path, tuple] = {}
    for path, body in sources.items():
        name = path.parent.name
        found[path.parent / "MAPPING.xlsx"] = (
            name, {**_source_sheets(name, body, policy, root, by_entity_type), **pipeline_sheets(body)},
            [path, path.parent / "quality.yaml"])
    for path in sorted((root / "pipelines").glob("*/pipeline.yaml")):
        body = files.load(path)
        found[path.parent / "MAPPING.xlsx"] = (path.parent.name, pipeline_sheets(body), [path])
    rows = relationship_rows(root, policy)
    if rows:
        found[root / "merge" / "relationships.xlsx"] = (
            "relationships", relationship_sheets(rows),
            [*files.part_files(root / "merge" / "relationships.yaml"),
             *files.part_files(root / "merge" / "reference-pins.yaml")])
    for entity_type, rules in sorted((policy.get("kinds") or {}).items()):
        yaml = root / "merge" / "entity_types" / f"{entity_type}.yaml"
        parts = sorted(path for path in (root.parent / "sources").glob(f"*/{files.SOURCE_POLICY}")
                       if entity_type in (files.load(path) or {}))
        found[yaml.with_suffix(".xlsx")] = (entity_type, _entity_type_sheets(entity_type, rules, by_entity_type.get(entity_type, {})), [yaml, *parts])
    return found


# --- the workbook file ----------------------------------------------------------------

def _trim(row: list[str]) -> list[str]:
    """A row without its trailing empty cells, as a spreadsheet reads back."""
    return row[:max((i + 1 for i, v in enumerate(row) if v), default=0)]


def read(path: Path) -> dict[str, list[list[str]]]:
    """A workbook's sheets as rows of text, blank rows kept so a row's number
    is its row in the spreadsheet (trailing blank rows dropped)."""
    from openpyxl import load_workbook

    book = load_workbook(path, read_only=True, data_only=True)
    try:
        sheets = {}
        for sheet in book.worksheets:
            rows = [_trim(["" if v is None else str(v) for v in row]) for row in sheet.iter_rows(values_only=True)]
            while rows and not rows[-1]:
                rows.pop()
            sheets[sheet.title] = rows
        return sheets
    finally:
        book.close()


def write(path: Path, sheets: dict[str, list[list[str]]], sources: list[Path] = ()) -> None:
    """Write a workbook, keeping the Notes sheet an existing one has; a new
    one starts its notes from the comments in its rules files."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font

    notes = read(path).get(NOTES) if path.exists() else [NOTES_HEADER, *comment_notes(*sources)]
    book = Workbook()
    book.remove(book.active)
    book.properties.created = book.properties.modified = SAVED_AT
    for title, rows in {**sheets, NOTES: notes or [NOTES_HEADER]}.items():
        sheet = book.create_sheet(title)
        for row in rows:
            sheet.append(row)
        for column in sheet.columns:
            width = max(len(str(c.value or "")) for c in column)
            sheet.column_dimensions[column[0].column_letter].width = min(max(width, 10), 60) + 2
            for c in column:
                c.alignment = Alignment(wrap_text=True, vertical="top")
                if isinstance(c.value, str) and c.value.startswith("="):
                    c.data_type = "s"  # text, never a formula
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        sheet.freeze_panes = "A2"
    # An .xlsx is a zip whose entries carry the time they were written: re-zip
    # them with a fixed one, so unchanged rules write the same bytes.
    buffer = io.BytesIO()
    book.save(buffer)
    fixed = io.BytesIO()
    with zipfile.ZipFile(buffer) as source, zipfile.ZipFile(fixed, "w", zipfile.ZIP_DEFLATED) as target:
        for item in source.infolist():
            entry = zipfile.ZipInfo(item.filename, date_time=SAVED_AT.timetuple()[:6])
            entry.compress_type = zipfile.ZIP_DEFLATED
            data = source.read(item.filename)
            if item.filename == "docProps/core.xml":  # openpyxl stamps the save time here
                data = re.sub(rb"(<dcterms:modified[^>]*>)[^<]*", rb"\g<1>" + _STAMP, data)
            target.writestr(entry, data)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(fixed.getvalue())


def differences(path: Path, sheets: dict[str, list[list[str]]]) -> list[str]:
    """What a workbook says that its rules do not, in plain text: rows added
    or removed, and cells changed. Rows are aligned by content, so one row
    added does not mark every row below it. Notes never differ."""
    if not path.exists():
        return ["missing; run `bezalel rules mapdoc write`"]
    found = read(path)
    out = []
    for title in sorted((set(sheets) | set(found)) - {NOTES}):
        want, have = sheets.get(title), found.get(title)
        want = None if want is None else [_trim(row) for row in want]
        if want is None or have is None:
            out.append(f"{title}: sheet {'added' if want is None else 'removed'} in the workbook")
            continue
        header = want[0] if want else []
        matcher = difflib.SequenceMatcher(a=[tuple(r) for r in want], b=[tuple(r) for r in have], autojunk=False)
        for op, a0, a1, b0, b1 in matcher.get_opcodes():
            if op == "equal":
                continue
            if op == "replace" and a1 - a0 == b1 - b0:
                for a, b, n in zip(want[a0:a1], have[b0:b1], range(b0, b1)):
                    for j in range(max(len(a), len(b))):
                        x, y = (a[j] if j < len(a) else ""), (b[j] if j < len(b) else "")
                        if x != y:
                            column = header[j] if j < len(header) else f"column {j + 1}"
                            out.append(f"{title} row {n + 1} ({a[0] if a else ''}), {column}: "
                                       f"rules say {json.dumps(x)}, workbook says {json.dumps(y)}")
                continue
            for row in want[a0:a1]:
                out.append(f"{title}: removed in the workbook: {' | '.join(row)}")
            for n, row in zip(range(b0, b1), have[b0:b1]):
                out.append(f"{title} row {n + 1}: added in the workbook: {' | '.join(row)}")
    return out
