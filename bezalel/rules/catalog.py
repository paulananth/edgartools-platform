"""The Data Catalog: every source, dataset and MDM field, published one way
from the rules to OpenMetadata (rules skill ticket 13).

Operator, 2026-09-28: the catalog server is OpenMetadata, "published one way
from the rules; nobody edits rules in it". So the rules are the only input,
and a publish makes the catalog equal to them: it creates or updates what the
rules name and deletes, inside its own service only, what they no longer name.

The catalog is one OpenMetadata database service, `edgartools-rules`:
- database `sources`: a schema per source; in it a table per feed (the files
  it captures) and a table per dataset (a Dataset Contract), whose columns are
  the source paths the dataset reads;
- database `mdm`, schema `clean`: a table per kind, whose columns are its MDM
  fields, each naming the datasets that fill it in order (the first with a
  value wins);
- lineage: feed to the datasets it captures, and dataset to kind, column by
  column (the source paths that fill each MDM field); no link between this
  service and a pipeline service (the server derives them; a publish removes them);
- from a source's approved profile (`profile.yaml`, written by data-profiling's
  `catalog` from approved findings: names and counts only) and its registered
  silver specs (`silver-*.yaml`, which replace the profile's proposal of the
  same table), database `silver`: a schema per source, a table per part, a
  column per silver field, each with the data quality rules it needs; and
  database `rdm`, schema `code_sets`: a
  table per code set the data needs, with lineage from each silver table that
  uses it;
- one subject domain per mastered kind and per relationship endpoint, the
  glossaries for those domains, and Gold on the master store and Silver on
  the prepared store. A relationship type is one vocabulary term, not a table: it
  is a value of the silver relationship table. Its allowed endpoint kinds describe the type, not observed links:
  configuration alone supplies no domain or glossary relationship edges.

`plan` is pure: the rules in, the catalog as data out. `publish` sends it.
"""

from __future__ import annotations

import datetime
import hashlib
import html
import json
import re
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable
from uuid import UUID
from urllib.error import HTTPError, URLError
from urllib.parse import quote as escape, urlencode, urlsplit
from urllib.request import Request, urlopen

from bezalel.silver_writer import spec as silver_spec

from . import files, inventory
from .inventory import rules_digest
from .mapdoc import critical_elements, mapped, paths, relationship_rows, winners

SERVICE = "edgartools-rules"
PIPELINES_SERVICE = SERVICE + "-pipelines"
SOURCES, MDM, MASTER_RECORDS = "sources", "mdm", "master_records"
SILVER, RDM, CODE_SETS = "silver", "rdm", "code_sets"
TEXT = "STRING"  # the catalog shows what a value means, not a database type
GOLD, SILVER_MARK = "Certification.Gold", "Certification.Silver"
# The kinds of an identity: the domain whose glossary holds the term, for a heading
# that does not start with a domain's display name (ticket 158, ticket 159).
KIND_HOME = {"Adviser": "company", "Audit Firm": "company", "Fund Company": "company",
             "Fund": "fund_structure", "Fund Series": "fund_structure"}
RELATIONSHIP_FACTS = (" Each link has a capacity, and holds over one or more dated intervals, "
                      "stated by a filing or observed from one.")
# The four data classes: tag name, its CONTEXT.md heading, and the words when CONTEXT.md has none.
DATA_CLASSES = (("master_data", "Master Data", "The mastered subjects."),
                ("reference_data", "Reference Data", "Code sets and crosswalks."),
                ("relationship", "", "A link between two mastered subjects, with a capacity and dated intervals."),
                ("transaction_data", "Transaction Data", "Rows landed from a source."))
# A silver field's logical type, as the catalog names it (OpenMetadata calls a 32-bit
# integer INT); any other type is text.
TYPES = {"BIGINT": "BIGINT", "INTEGER": "INT", "DOUBLE": "DOUBLE", "DECIMAL": "DECIMAL", "BOOLEAN": "BOOLEAN",
         "DATE": "DATE", "TIMESTAMP": "TIMESTAMP", "TIMESTAMP WITH TIME ZONE": "TIMESTAMP"}


def quote(name: str) -> str:
    """One part of an OpenMetadata fully qualified name: a name holding a dot
    is quoted, as the server's own `FullyQualifiedName.quoteName` does."""
    return f'"{name}"' if "." in name else name


def fqn(*parts: str) -> str:
    return ".".join(quote(p) for p in parts)


_location = inventory.location


def _file(root: Path, location: str) -> Path:
    """The file a `_location` names."""
    return (root.parent if location.startswith("sources/") else root) / location


_kinds = inventory.kinds_of


def _classified(kinds: dict, code: str) -> set[str]:
    """The fields a kind's classification rule reads from this dataset."""
    read = set()
    for rules in kinds.values():
        for rule in rules.get("rules") or []:
            if rule.get("family") == "classification" and rule.get("source") == code:
                for step in rule.get("steps") or []:
                    read |= {(w.get("args") or {}).get("field") for w in step.get("when") or []}
    return read - {None}


def _identifier_words(root: Path) -> dict[str, str]:
    """What each identifier is, in its own rules file's words (`identifiers/*.yaml`), by identifier name; the
    short name a dataset uses (`cik`) also finds its `sec_` file."""
    words = {}
    for path in sorted((Path(root) / "identifiers").glob("*.yaml")):
        body = files.load(path) or {}
        if body.get("identifier") and body.get("description"):
            words[body["identifier"]] = str(body["description"])
    return {**{name.removeprefix("sec_"): text for name, text in words.items() if name.startswith("sec_")}, **words}


FIELDS = "catalog-fields.yaml"


def _field_words(root: Path) -> dict[str, dict[str, str]]:
    """`sources/catalog-fields.yaml`: what each master field is, by kind then field, in the words of its source or
    standard. Catalog-only: no merge rule reads it. No file, no words."""
    path = files.sources_root(root) / FIELDS
    try:
        body = files.combined(path)
    except files.RulesFileError as error:
        raise CatalogError(f"{path}: holds `kinds`: {error}") from error
    kinds = body.get("kinds") or {}
    if set(body) - {"kinds"} or not isinstance(kinds, dict) or not all(
            isinstance(fields, dict) and all(isinstance(k, str) and isinstance(w, str) and w.strip() for k, w in fields.items())
            for fields in kinds.values()):
        raise CatalogError(f"{path}: holds `kinds`, each a mapping of a field to its words")
    return {str(kind): {str(field): " ".join(words.split()) for field, words in fields.items()} for kind, fields in kinds.items()}


def _dataset(source: str, code: str, contract: dict, kinds: list[str], fills: dict[str, set],
             classified: set[str], identifier_words: dict[str, str] | None = None,
             field_words: dict[str, dict[str, str]] | None = None) -> tuple[dict, list[dict]]:
    """A dataset's table, and its lineage to each kind it fills. `fills`:
    kind -> the fields the merge takes from this dataset (`winners`)."""
    adapter = contract.get("adapter") or {}
    uses: dict[str, list[str]] = defaultdict(list)  # source path -> what it is used for
    to_field: dict[str, list[str]] = defaultdict(list)  # MDM field -> source paths
    for ident, path in (adapter.get("identifiers") or {}).items():
        what = (identifier_words or {}).get(ident)
        uses[path].append(f"Identifier `{ident}`" + (f" ({what.rstrip('.')})" if what else ""))
    for path in adapter.get("record_key") or []:
        uses[path].append("Record key")
    for section, used in (("fields", "MDM field"), ("matching", "Matching only")):
        for field, spec in mapped(adapter, section).items():
            for part, path in paths(spec):
                words = next((field_words[kind][field] for kind in kinds if field in (field_words or {}).get(kind, {})), "")
                uses[path].append(f"{used} `{field}`" + (f" ({part})" if part else "") + (f": {words.rstrip('.')}" if words and section == "fields" else ""))
                if section == "fields":
                    to_field[field].append(path)
    if adapter.get("kind_field"):
        uses[adapter["kind_field"]].append("Decides the kind")
    for path in classified:
        uses[path].append("Read by the classification rule")
    critical = [f"`{field}`: {test}" for _, field, test in critical_elements(contract.get("quality") or {})]
    record = contract.get("record_key") or "one source record"
    subjects = " and ".join(_display(kind) for kind in kinds) or "no mastered subject"
    about = [f"One record is {record}.", f"These records become {subjects}."]
    for kind in kinds:
        filled = sorted(fills.get(kind, set()) & set(to_field))
        label = _display(kind)
        about.append(f"It supplies {len(filled)} {label} fields." if filled else f"It supplies no {label} fields.")
    if critical:
        about.append("A record missing a required item is held back and is not merged.")
    table = {"name": code, "displayName": _sentence(f"One record is {record}", 80),
             "databaseSchema": fqn(SERVICE, SOURCES, source), "description": " ".join(about),
             "columns": [{"name": path, "dataType": TEXT, "description": "; ".join(used) + "."}
                         for path, used in sorted(uses.items())]}
    at = fqn(SERVICE, SOURCES, source, code)
    lineage = []
    for kind in kinds:
        columns = [{"fromColumns": [f"{at}.{quote(p)}" for p in sorted(set(read))],
                    "toColumn": fqn(SERVICE, MDM, MASTER_RECORDS, kind, field)}
                   for field, read in sorted(to_field.items()) if field in fills.get(kind, set())]
        if columns:
            lineage.append({"from": at, "to": fqn(SERVICE, MDM, MASTER_RECORDS, kind), "columns": columns,
                            "description": f"`{code}` fills these {kind} fields."})
    return table, lineage


def _profile(source: str, profile: dict) -> tuple[list[dict], dict[str, set]]:
    """A source's approved profile: a silver table per part, and which of its tables
    use each code set (for the rdm tables and their lineage)."""
    tables, uses = [], defaultdict(set)
    for part in profile.get("parts") or []:
        silver = part["silver"]
        rules = defaultdict(list)
        for rule in part.get("quality") or []:
            failed = f", {rule['failed_rows']} rows failed it when profiled" if rule["failed_rows"] else ""
            rules[rule["column"]].append(f"{rule['check']} ({rule['proposal']}{failed}): {rule['why']}")
        columns = []
        for field in silver["fields"]:
            about = [f"{'Nullable' if field['nullable'] else 'Always filled'}; sensitivity {field['sensitivity']}."]
            if field.get("code_set"):
                about.append(f"A code of RDM code set `{field['code_set']}`.")
                uses[field["code_set"]].add((fqn(SERVICE, SILVER, source, silver["table"]), field["name"]))
            about += [f"Data quality: {r}." for r in rules.get(field["name"], [])]
            columns.append({"name": field["name"], "dataType": TYPES.get(str(field["type"]).upper(), TEXT),
                            "description": " ".join(about)})
        about = [f"Part `{part['part']}` of `{profile['dataset']}`: {part['class']} data, {part['rows']} rows when "
                 f"profiled.", f"Key: {', '.join(silver['key']) or 'none found'}; load mode {silver['load_mode']}."]
        if part.get("kind"):
            about.append(f"MDM kind `{part['kind']}`.")
        about += [f"`{link['source_key']}` finds the master of `{link['to_part']}`."
                  for link in silver.get("links") or []]
        about += [f"Data quality: {r}." for r in rules.get(None, [])]
        tables.append({"name": silver["table"], "databaseSchema": fqn(SERVICE, SILVER, source),
                       "description": " ".join(about), "columns": columns})
    return tables, uses


def _registered(source: str, spec: dict) -> dict:
    """A silver table as `silver register` makes it from the source's spec
    (`silver-*.yaml`): its columns, the quality
    column its checks write and the load time it adds (`silver_spec.columns`)."""
    spec = silver_spec.check(spec)
    checks = defaultdict(list)
    for check in spec.get("dq_checks") or []:
        checks[check.get("column")].append(f"{check['id']} ({check['on_fail']}): {check['why']}")
    columns = []
    for column in spec["columns"]:
        about = [column.get("definition") or "",
                 f"{'Nullable' if column['nullable'] else 'Always filled'}; sensitivity {column['sensitivity']}."]
        about += [f"Data quality: {c}." for c in checks.get(column["name"], [])]
        columns.append({"name": column["name"], "dataType": TYPES.get(str(column["type"]).upper(), TEXT),
                        "description": " ".join(a for a in about if a)})
    columns += [{"name": name, "dataType": "TIMESTAMP", "description": "When the row's delivered values were last "
                 "written (the as-at time)."} for name in silver_spec.added_time(spec)]
    if [c["name"] for c in columns] != silver_spec.columns(spec):
        raise ValueError(f"The catalog must show every column {spec['table']} lands: {silver_spec.columns(spec)}")
    about = [spec.get("definition") or "", f"Grain: {spec['grain']}." if spec.get("grain") else "",
             f"Key: {', '.join(spec['key'])}; load mode {spec['load_mode']}."]
    about += [f"Data quality: {c}." for c in checks.get(None, [])]
    description = " ".join(a for a in about if a)
    return {"name": spec["table"], "displayName": _sentence(spec.get("definition") or spec["table"], 80),
            "databaseSchema": fqn(SERVICE, SILVER, source),
            "description": description, "columns": columns}


def _profiles(root: Path) -> tuple[list[dict], list[dict], list[dict]]:
    """Every source's silver schema and tables, a table per code set the profiled
    data needs, and lineage from each code set to the tables using it. A table
    the source registers (`silver-*.yaml`, what `silver register` makes) replaces
    its approved profile's proposal of the same name, so the catalog shows the
    table as it lands."""
    tables, lineage = [], []
    silver_schemas, code_sets, used_by = [], {}, defaultdict(set)
    registered = {}
    specs = _silver_specs(root)
    for path, spec in specs:
        table = _registered(_silver_key(root, path), spec)
        registered[(table["databaseSchema"], table["name"])] = table
    if any(_silver_key(root, path) == inventory.CORE for path, _ in specs):
        silver_schemas.append({"name": inventory.CORE, "database": fqn(SERVICE, SILVER),
                               "description": "The core silver tables: the master of each source record, the relationships "
                                              "and their evidence, the set-aside values and the changed partitions (rules/silver/)."})
    for path in sorted(files.sources_root(root).glob("*/profile.yaml")):
        profile, source = files.load(path), path.parent.name
        silver_schemas.append({"name": source, "database": fqn(SERVICE, SILVER),
                               "description": f"Silver tables of `{source}`, from its approved profile "
                                              f"(sources/{source}/profile.yaml)."})
        found, uses = _profile(source, profile)
        tables += found
        for code_set in profile.get("code_sets") or []:
            known = code_sets.setdefault(code_set["code_set"], {"codes": 0, "columns": [], "existing": False})
            known["codes"] = max(known["codes"], code_set["codes"])
            known["columns"] += [f"{source}: {c}" for c in code_set["columns"]]
            known["existing"] |= code_set["existing"]
        for name, at in uses.items():
            used_by[name] |= at
    tables = [t for t in tables if (t["databaseSchema"], t["name"]) not in registered]
    tables += [registered[k] for k in sorted(registered)]
    profiled = {s["name"] for s in silver_schemas}
    for source in sorted({path.parent.name for path in files.sources_root(root).glob("*/silver-*.yaml")} - profiled):
        silver_schemas.append({"name": source, "database": fqn(SERVICE, SILVER),
                               "description": f"Silver tables of `{source}`, as registered "
                                              f"(sources/{source}/silver-*.yaml)."})
    for name, known in sorted(code_sets.items()):
        tables.append({"name": name, "databaseSchema": fqn(SERVICE, RDM, CODE_SETS),
                       "description": f"RDM code set `{name}` (reference data; a code may have a Reference Hierarchy)"
                       + (" (published)" if known["existing"] else
                                                                 " (proposed: a draft until approved in RDM)")
                       + f": {known['codes']} codes when profiled. Used by " + ", ".join(sorted(known["columns"])) + ".",
                       "columns": [{"name": "code", "dataType": TEXT,
                                    "description": f"A code of `{name}`, as the source writes it; a column that names this code set holds one of these."},
                                   {"name": "label", "dataType": TEXT,
                                    "description": f"The words that say what a `{name}` code means, as the code set gives them."}]})
        shown = {_table_name(table): {c["name"] for c in table["columns"]} for table in tables}
        for at in sorted({table for table, _ in used_by[name]}):
            mapped = sorted(column for table, column in used_by[name] if table == at and column in shown.get(at, ()))
            lineage.append({"from": fqn(SERVICE, RDM, CODE_SETS, name), "to": at,
                            "columns": [{"fromColumns": [fqn(SERVICE, RDM, CODE_SETS, name, "code")],
                                         "toColumn": f"{at}.{quote(column)}"} for column in mapped],
                            "description": f"Values of `{at}` are codes of `{name}`."})
    return silver_schemas, tables, lineage


NOT_PROFILED = " Not profiled yet."


def _profiles_of(root: Path) -> dict[str, dict]:
    """Each source's approved profile summary (`profile.yaml`), by source; none for a source without one."""
    return {path.parent.name: files.load(path) for path in sorted(files.sources_root(root).glob("*/profile.yaml"))}


def _profile_text(profile: dict | None) -> str:
    """What a source schema says of its profile: names, counts and dates only."""
    if not profile:
        return NOT_PROFILED
    return (f" Profile: {profile.get('dataset', 'unnamed')}; {len(profile.get('parts') or [])} parts, profiled "
            f"{str(profile.get('profiled_at') or 'undated')[:10]}, approved {str(profile.get('approved_at') or 'undated')[:10]}.")


def _kind_profile_text(kind: str, profiles: dict[str, dict]) -> str:
    """What a kind table says of the profiles that feed it."""
    fed = [(source, sum(1 for part in profile.get("parts") or [] if part.get("kind") == kind))
           for source, profile in sorted(profiles.items())]
    fed = [(source, count) for source, count in fed if count]
    if not fed:
        return NOT_PROFILED
    return " " + " ".join(f"Profiled from {source}: {count} part{'s' if count != 1 else ''}." for source, count in fed)


def _profile_marks(profiles: dict[str, dict]) -> list[dict]:
    """The native table profile of each profiled silver table: its rows and columns when profiled."""
    marks = []
    for source, profile in sorted(profiles.items()):
        if not profile.get("profiled_at"):
            continue  # no date, no native profile: it needs a time
        when = datetime.datetime.fromisoformat(str(profile["profiled_at"]))
        stamp = int(when.replace(tzinfo=when.tzinfo or datetime.timezone.utc).timestamp() * 1000)  # no zone means UTC
        for part in profile.get("parts") or []:
            silver = part["silver"]
            marks.append({"table": fqn(SERVICE, SILVER, source, silver["table"]), "timestamp": stamp,
                          "rowCount": part["rows"], "columnCount": len(silver["fields"])})
    return marks


def _registered_names(root: Path) -> set[str]:
    """Full names of the silver tables a `silver-*.yaml` registers."""
    return {_table_name(_registered(_silver_key(root, path), spec)) for path, spec in _silver_specs(root)}


_silver_key = inventory.dataset_key


def _silver_specs(root: Path) -> list[tuple[Path, dict]]:
    """Each silver spec file (a source's, then the core tables') and the spec it registers, its values read from the
    rules files it names."""
    from bezalel.silver_writer.cli import spec_file

    found = [*sorted(files.sources_root(root).glob("*/silver-*.yaml")), *sorted((Path(root) / "silver").glob("silver-*.yaml"))]
    return [(path, spec_file(path, None)) for path in found]


def _feeds(body: dict) -> list[tuple[str, dict]]:
    """A source's declared feeds, by name."""
    return sorted(((body.get("acquisition") or {}).get("feeds") or {}).items())


def _pipeline_service_name(scope: str, owner: str) -> str:
    return f"{PIPELINES_SERVICE}-{scope}-{owner.replace('.', '-')}"


PRODUCTS = "catalog-products.yaml"
PRODUCT_KEYS = {"display_name", "domain", "type", "description", "master", "tables", "inputs"}


def _catalog_products(root: Path) -> dict:
    """`sources/catalog-products.yaml`: the data products and the display words. No file, no product and no word."""
    path = files.sources_root(root) / PRODUCTS
    try:
        body = files.combined(path)
    except files.RulesFileError as error:
        raise CatalogError(f"{path}: holds `words` and `products`") from error
    if set(body) - {"words", "products"}:
        raise CatalogError(f"{path}: holds `words` and `products`")
    words, products = body.get("words") or {}, body.get("products") or {}
    if not isinstance(words, dict) or not isinstance(products, dict):
        raise CatalogError(f"{path}: holds `words` and `products`")
    for name, product in products.items():
        if (not isinstance(product, dict) or set(product) - PRODUCT_KEYS
                or not all(isinstance(product.get(key), str) and product[key]
                           for key in ("display_name", "domain", "type", "description"))
                or product.get("type") not in ("DATASET", "DERIVED_DATA")
                or bool(product.get("master")) == bool(product.get("tables"))
                or not set(product.get("inputs") or []) <= set(product.get("tables") or [])):
            raise CatalogError(f"{path}: product {name} has a display name, domain, type (DATASET or DERIVED_DATA) and "
                               "description, and is `master: true` or names its `tables` and the `inputs` among them")
    return {"words": {str(k).lower(): v for k, v in words.items()}, "products": products}


def _visible_name(raw: str, words: dict) -> str:
    """A short label for the catalog canvas. The technical name stays the identity."""
    parts = raw.replace(".", " ").replace("-", " ").replace("_", " ").split()
    return " ".join(words.get(part.lower(), part.capitalize()) for part in parts)


PROVIDERS = files.PROVIDERS
PROVIDER_FIELDS = ("provider", "authority", "publishes", "changes", "cadence", "access", "capture")
PROVIDER_REQUIRED = ("provider", "authority", "cadence", "access")


def _providers(root: Path, sources: dict[Path, dict]) -> dict[str, str]:
    """What each source's provider says about it, as a paragraph per source, from `sources/providers.yaml`.
    A source with no entry has no paragraph; an entry naming no declared source is refused."""
    path = files.sources_root(root) / PROVIDERS
    entries = files.combined(path).get("sources") or {}
    declared = {source_path.parent.name for source_path in sources}
    if not isinstance(entries, dict) or set(entries) - declared:
        raise CatalogError(f"{path}: sources must map declared source names, not {sorted(set(entries) - declared)}")
    found = {}
    for name, entry in sorted(entries.items()):
        if (not isinstance(entry, dict) or set(entry) - set(PROVIDER_FIELDS)
                or any(not isinstance(entry.get(key), str) or not entry[key].strip() for key in PROVIDER_REQUIRED)):
            raise CatalogError(f"{path}: {name} needs {PROVIDER_REQUIRED} as text and may add only {PROVIDER_FIELDS}")
        labels = (("provider", "Provider"), ("authority", "Authoritative page"), ("publishes", "Publishes"),
                  ("changes", "Learn what changed"), ("cadence", "Cadence"), ("access", "Access rules"),
                  ("capture", "Our capture"))
        found[name] = " ".join(f"{label}: {str(entry[key]).strip().rstrip('.')}." for key, label in labels if entry.get(key))
    return found


def _pipeline_services(pipelines: list[dict], root: Path, providers: dict[str, str]) -> list[dict]:
    words = _catalog_products(root)["words"]
    by_name = {}
    for pipeline in pipelines:
        by_name.setdefault(pipeline["service"], pipeline)
    digest = rules_digest(root) if by_name else ""
    return [{"name": name,
             "displayName": _visible_name(pipeline["name"].split(":", 2)[1], words),
             "serviceType": "CustomPipeline",
             "description": "Configured source and standalone pipeline definitions; "
                            f"rules digest `{digest}`. "
                            "This catalog does not enable schedules or run workloads."
                            + _provider_paragraph(*pipeline["name"].split(":", 2)[:2], providers)}
            for name, pipeline in sorted(by_name.items())]


def _provider_paragraph(scope: str, owner: str, providers: dict[str, str]) -> str:
    """The provider paragraph of a source's pipelines, set after their description; empty for a standalone pipeline."""
    return f" {providers[owner]}" if scope == "source" and owner in providers else ""


# What a step does, for the steps a steward can see fail. Any other step is plumbing and is not drawn.
STEWARD_STEPS = {
    "artifact.copy": "copies the captured files",
    "provider.capture": "captures the provider's files",
    "source.combine": "combines what the earlier steps read",
    "mdm.prepare": "prepares the records and holds back any that fail a configured data quality check",
    "mastering.merge": "merges the prepared records into the master",
    "silver.land": "lands the records in Silver and runs that table's data quality checks",
    "silver.derive": "derives a Silver table from landed records",
}
RUN_FILE_READ = "reads the pinned run file the target relies on"


def _steward_steps(target: dict) -> list[dict]:
    """The steps of a target a steward can see fail: capture, combine, prepare,
    merge, land and derive, and the step that reads a pinned run file."""
    run_files = (target.get("run") or {}).get("files") or []
    return [step for step in target.get("steps") or []
            if step["operation"] in STEWARD_STEPS
            or (step["operation"] == "source.read" and (step.get("input") or {}).get("runfile") in run_files)]


def _is_step(pipeline: dict) -> bool:
    """A step pipeline is named `scope:owner:target:step`; a target pipeline has three parts."""
    return pipeline["name"].count(":") == 3


def _step_pipelines(pipeline: dict, target: dict, words: dict) -> list[dict]:
    """One Pipeline per step a steward can see fail, each carrying that step as its task."""
    return [{"name": f"{pipeline['name']}:{step['name']}",
             "displayName": f"{_visible_name(step['name'], words)}: {pipeline['displayName']}",
             "service": pipeline["service"],
             "description": f"Step `{step['name']}` of {pipeline['displayName']}: "
                            f"{STEWARD_STEPS.get(step['operation'], RUN_FILE_READ)}. "
                            f"Declared checks: {step.get('checks') or []}. Definition only.",
             "pipelineLocation": pipeline["pipelineLocation"],
             "tasks": [{"name": step["name"], "taskType": step["operation"],
                        "description": f"Step `{step['name']}` of {pipeline['displayName']}. "
                                       f"Declared checks: {step.get('checks') or []}.",
                        "downstreamTasks": []}]}
            for step in _steward_steps(target)]


def _load_jobs(root: Path) -> set[tuple[str, str]] | None:
    """The (source, target) pairs the load jobs file lists, or None when it lists none: the jobs data operations runs."""
    listed = files.combined(root / "load-jobs.yaml").get("subpipelines") or []
    return {(job["source"], job["target"]) for job in listed} or None


def _pipelines(root: Path, sources: dict[Path, dict], providers: dict[str, str]) -> list[dict]:
    """Native catalog pipelines: one for each load job of a source (a target data operations runs) and each standalone
    target, and for each job the step pipelines that carry its lineage."""
    words = _catalog_products(root)["words"]
    jobs = _load_jobs(root)
    owners = {}
    result = []
    for folder, scope, filename in ((files.sources_root(root), "source", "source.yaml"),
                                    (root / "pipelines", "pipeline", "pipeline.yaml")):
        for path in sorted(folder.glob("*/" + filename)):
            body = sources[path] if scope == "source" else files.load(path)
            catalog_metadata = body.get("catalog") or {}
            if not isinstance(catalog_metadata, dict):
                raise CatalogError(f"{path}: catalog must be a mapping")
            catalog_pipelines = catalog_metadata.get("pipelines") or {}
            if (not isinstance(catalog_pipelines, dict)
                    or any(not isinstance(metadata, dict) for metadata in catalog_pipelines.values())):
                raise CatalogError(f"{path}: catalog.pipelines must map target names to metadata")
            targets = (body.get("bookkeeping") or {}).get("targets") or {}
            unknown = set(catalog_pipelines) - set(targets)
            if unknown:
                raise CatalogError(f"{path}: catalog.pipelines names undeclared targets {sorted(unknown)}")
            for name, target in sorted(targets.items()):
                if scope == "source" and jobs is not None and (body.get("source") or path.parent.name, name) not in jobs:
                    continue  # a target no load job runs (a capture, an extract) is no pipeline of the catalog
                pipeline_metadata = catalog_pipelines.get(name, {})
                if (not isinstance(pipeline_metadata, dict)
                        or set(pipeline_metadata) - {"display_name"}
                        or ("display_name" in pipeline_metadata
                            and (not isinstance(pipeline_metadata["display_name"], str)
                                 or not pipeline_metadata["display_name"].strip()))):
                    raise CatalogError(f"{path}: catalog.pipelines.{name} supports a nonempty display_name only")
                steps = target.get("steps") or []
                tasks = [{"name": step["name"], "taskType": step["operation"],
                          "description": f"Key: {step.get('key')}. Leases: {step.get('leases') or []}. "
                                         f"Checks: {step.get('checks') or []}.",
                          "downstreamTasks": [other["name"] for other in steps
                                              if step["name"] in (other.get("requires") or [])]}
                         for step in steps]
                service_name = _pipeline_service_name(scope, path.parent.name)
                owner = (scope, path.parent.name)
                previous = owners.setdefault(service_name, owner)
                if previous != owner:
                    raise CatalogError(f"Pipeline service name collision for {service_name}")
                pipeline = {"name": f"{scope}:{path.parent.name}:{name}",
                            "displayName": pipeline_metadata.get("display_name")
                            or f"{_visible_name(path.parent.name, words)} {_visible_name(name, words)}",
                            "service": service_name,
                            "description": f"Configured {scope} `{path.parent.name}`, target `{name}`. "
                                           f"Definition only; approval, activation and runs are separate. "
                                           f"Run checks: {target.get('checks') or []}."
                                           + _provider_paragraph(scope, path.parent.name, providers),
                            "pipelineLocation": _location(root, path), "tasks": tasks}
                result.append(pipeline)
                if scope == "source":
                    result += _step_pipelines(pipeline, target, words)
    return result


def _literal(pattern: str) -> str:
    """The longest path segment of a file pattern that has no wildcard."""
    return max((part for part in pattern.split("/") if part and not set(part) & set("*?[")), key=len, default="")


def _read_feeds(source: str, body: dict, steps: list[dict], families: dict[str, list[tuple[str, str]]]) -> list[tuple[str, str]]:
    """The (source, feed) pairs a target reads. A source with feeds of its own
    reads the one a step's file pattern names, or its only feed; a source with
    none reads the feeds that capture its bronze family."""
    if not any(step["operation"] in ("source.read", "artifact.copy", "provider.capture") for step in steps):
        return []
    own = _feeds(body)
    if not own:
        return families.get((body.get("bronze") or {}).get("family"), [])
    named = {_literal(step["input"]["files"]) for step in steps
             if isinstance((step.get("input") or {}).get("files"), str)}
    chosen = [(source, name) for name, spec in own if spec.get("family") in named]
    return chosen or ([(source, own[0][0])] if len(own) == 1 else [])


def _file_table(source: str, name: str, text: str) -> dict:
    return {"name": name, "databaseSchema": fqn(SERVICE, SOURCES, source), "description": text,
            "columns": [{"name": "record", "dataType": TEXT, "description": "One entry of the file."}]}


def _control_feeds(root: Path, folder: str, source: str, contract: str, read: list[tuple[str, str]],
                   bodies: dict[str, dict]) -> list[tuple[str, str]]:
    """The feeds a run file is built from: each key its contract requires that
    names a source gives that source's feeds, and a key that starts this
    source's own name gives the feeds this target reads."""
    path = files.sources_root(root) / folder / contract
    required = ((files.load(path).get("read") or {}).get("require") or []) if path.is_file() else []
    built = []
    for key in required:
        other = next((name for name, body in bodies.items() if key in (name, body.get("source"))), None)
        if other is not None and other != folder:
            built += [(bodies[other].get("source") or other, feed) for feed, _ in _feeds(bodies[other])]
        elif source.startswith(key + "."):
            built += read
    return sorted(set(built))


def _ancestors(steps: list[dict]) -> dict[str, set[str]]:
    """Each step's earlier steps, through `requires`, however far back."""
    by_name = {step["name"]: step for step in steps}
    found: dict[str, set[str]] = {}

    def up(name: str) -> set[str]:
        if name not in found:
            found[name] = set()
            for earlier in by_name[name].get("requires") or []:
                found[name] |= {earlier} | up(earlier)
        return found[name]
    return {name: up(name) for name in by_name}


def _governed(pipelines: list[dict], tables: list[dict], table_lineage: list[dict], root: Path,
              families: dict[str, list[tuple[str, str]]],
              sources: dict[Path, dict]) -> tuple[list[dict], list[dict], list[dict]]:
    """The path a steward follows for each source target: the feeds and
    reference files it reads, the run file it relies on and what builds it,
    then the steps that can fail, and the tables they publish. Returns the
    reference and run-file tables, their lineage, and the edges of
    the step pipelines: an inbound edge ends on the step, a `next` edge joins
    two steps."""
    table_names = {_table_name(table) for table in tables}
    lineage_by_dataset: dict[str, set[str]] = defaultdict(set)
    for edge in table_lineage:
        if edge["to"].startswith(fqn(SERVICE, MDM) + "."):
            lineage_by_dataset[edge["from"]].add(edge["to"])
    bodies = {path.parent.name: body for path, body in sources.items()}
    all_families = set(families)
    new_tables, new_lineage, edges = [], [], []
    for pipeline in pipelines:
        scope, _, rest = pipeline["name"].partition(":")
        folder, _, target_name = rest.partition(":")
        if scope != "source" or _is_step(pipeline):
            continue
        body = bodies[folder]
        source = body.get("source") or folder
        target = (body.get("bookkeeping") or {}).get("targets", {}).get(target_name, {})
        steps = target.get("steps") or []
        names = [step["name"] for step in _steward_steps(target)]
        if not names:
            continue
        ancestors = _ancestors(steps)
        label = pipeline.get("displayName") or target_name

        def at(step: str) -> str:
            return fqn(pipeline["service"], f"{pipeline['name']}:{step}")

        def first(step: str) -> list[str]:
            """The steps a steward sees first after this one."""
            reaching = [name for name in names if step == name or step in ancestors[name]]
            return [name for name in reaching if not any(other != name and other in ancestors[name] for other in reaching)]
        inbound: dict[tuple[str, str], str] = {}
        outbound: dict[tuple[str, str], str] = {}
        read: list[tuple[str, str]] = []
        for step in steps:
            operation, spec = step["operation"], step.get("input") or {}
            if operation not in ("source.read", "artifact.copy", "provider.capture") or spec.get("runfile"):
                continue
            pattern = spec.get("files")
            name = _literal(pattern) if isinstance(pattern, str) else ""
            if name and name not in all_families:
                table = fqn(SERVICE, SOURCES, source, name)
                if table not in table_names:
                    new_tables.append(_file_table(source, name, f"Reference file `{name}`: files `{source}` reads "
                                                  "that no feed captures. Its steps name it, not a feed."))
                    table_names.add(table)
                for seen in first(step["name"]):
                    inbound[(seen, table)] = f"Step `{seen}` of {label} reads reference file `{name}`."
                continue
            feeds = _read_feeds(source, body, [step], families)
            read += feeds
            for owner, feed in feeds:
                for seen in first(step["name"]):
                    inbound[(seen, fqn(SERVICE, SOURCES, owner, feed))] = f"Step `{seen}` of {label} reads feed `{feed}`."
        run_files = (target.get("run") or {}).get("files") or []
        for step in steps:
            name = (step.get("input") or {}).get("runfile")
            if name not in run_files:
                continue
            table = fqn(SERVICE, SOURCES, source, name)
            built = _control_feeds(root, folder, source, str(step["input"].get("contract")), sorted(set(read)), bodies)
            if table not in table_names:
                new_tables.append(_file_table(source, name, f"Run file `{name}`: a pinned file a step of `{source}` "
                                              "reads, built from " + (", ".join(f"`{feed}`" for _, feed in built)
                                                                        or "no declared feed") + "."))
                table_names.add(table)
                new_lineage += [{"from": fqn(SERVICE, SOURCES, owner, feed), "to": table, "columns": [],
                                 "description": f"Run file `{name}` is built from feed `{feed}`."}
                                for owner, feed in built]
            for seen in first(step["name"]):
                inbound[(seen, table)] = f"Step `{seen}` of {label} reads run file `{name}`."
        prepared = {step["name"]: fqn(SERVICE, SOURCES, source, keys["dataset"])
                    for step in steps if step["operation"] == "mdm.prepare"
                    if (keys := (step.get("input") or {}).get("keys") or {}).get("dataset")}
        for step, dataset in prepared.items():
            if dataset in table_names and step in names:
                outbound[(step, dataset)] = f"Step `{step}` of {label} prepares this dataset."
        for step in steps:
            if step["operation"] != "mastering.merge" or step["name"] not in names:
                continue
            earlier = {dataset for prep, dataset in prepared.items() if prep in ancestors[step["name"]]}
            for dataset in earlier & table_names:
                inbound[(step["name"], dataset)] = f"Step `{step['name']}` of {label} merges this dataset."
            for dataset in earlier or {fqn(SERVICE, SOURCES, source, code) for code in body.get("dataset_contracts") or {}}:
                for table in lineage_by_dataset.get(dataset, set()) & table_names:
                    outbound[(step["name"], table)] = f"Step `{step['name']}` of {label} publishes this mastered table."
        for step in steps:
            silver_table = ((step.get("input") or {}).get("keys") or {}).get("silver")
            if step["operation"] in ("silver.land", "silver.derive") and silver_table and step["name"] in names:
                table = fqn(SERVICE, SILVER, folder, silver_table)
                if table in table_names:
                    outbound[(step["name"], table)] = f"Step `{step['name']}` of {label} writes this Silver table."
        edges += [{"pipeline": at(step), "table": table, "description": text, "inbound": True}
                  for (step, table), text in sorted(inbound.items())]
        edges += [{"pipeline": at(step), "table": table, "description": text}
                  for (step, table), text in sorted(outbound.items())]
        merged = {name for name in names if any(spec["name"] == name and spec["operation"] == "mastering.merge" for spec in steps)}
        for before in names:
            for after in names:
                between = any(before in ancestors[mid] and mid in ancestors[after] for mid in names)
                if before not in ancestors[after] or between or (before in prepared and after in merged and prepared[before] in table_names):
                    continue
                edges.append({"pipeline": at(before), "next": at(after),
                              "description": f"Step `{after}` of {label} runs after step `{before}`."})
    return new_tables, new_lineage, edges


def _type_text(row: dict, rows: list[dict]) -> str:
    """A relationship type's meaning: its definition, the kinds it may join and its capacities. A type is a value of
    the relationship table, so it has a vocabulary term and no table of its own."""
    props = row.get("properties") or {}
    roles = ", ".join(r["label"] for r in rows if r.get("parent_code") == row["code"] and r.get("label"))
    origin = ", ".join(_display(code) for code in (props.get("from") or []))
    destination = ", ".join(_display(code) for code in (props.get("to") or []))
    text = row.get("definition") or row["label"]
    if origin or destination:
        text += f" Allowed endpoints: from {origin or 'one subject'} to {destination or 'one subject'}."
    if roles:
        text += f" Roles: {roles}."
    return text + RELATIONSHIP_FACTS


def _display(name: str) -> str:
    return " ".join(part.capitalize() for part in name.replace("-", " ").split("_"))


def _sentence(text: str, limit: int = 220) -> str:
    plain = " ".join(str(text).replace("`", "").split())
    sentence = plain.split(". ")[0].strip(" .")
    if len(sentence) > limit:
        sentence = sentence[: limit - 1].rstrip() + "…"
    return sentence


def _owned(schemas: list[dict], owners: dict[str, str]) -> list[dict]:
    """The source and silver schemas of each source carry its owner team as `owner` (none when the rules name none),
    so the catalog shows what the rules say and the tables in them take it from the schema."""
    own = {fqn(SERVICE, SOURCES), fqn(SERVICE, SILVER)}
    return [{**schema, "owner": owners.get(schema["name"])} if schema.get("database") in own else schema
            for schema in schemas]


def _table_name(table: dict) -> str:
    return f"{table['databaseSchema']}.{quote(table['name'])}"


def _store(name: str) -> str:
    """The plan database in a table's fully qualified name."""
    return name[len(SERVICE) + 1:].split(".", 1)[0].strip('"')


def _context_terms(root: Path) -> list[tuple[str, str]]:
    """Bold terms in the two glossary sections of CONTEXT.md, when that file
    sits beside the rules. A copy of the rules alone has no second glossary."""
    path = root.parent / "CONTEXT.md"
    if not path.is_file():
        return []
    text = path.read_text()
    chunks = []
    for heading in ("### MDM identities and mastering", "### Data classes, reference data and agent context"):
        start = text.find(heading)
        if start < 0:
            continue
        rest = text[start + len(heading):]
        stop = rest.find("\n### ")
        chunks.append(rest if stop < 0 else rest[:stop])
    found = []
    for match in re.finditer(r"\*\*(.+?)\*\*:\n(.*?)(?=\n\*\*|\Z)", "\n".join(chunks), re.S):
        block = match.group(2).strip()
        definition, _, avoid = block.partition("_Avoid_:")
        description = " ".join(definition.split())
        if avoid.strip():
            description += "\n\nAvoid: " + " ".join(avoid.split())
        found.append((match.group(1).strip(), description))
    return found


def _data_classes(root: Path, tables: list[dict], kinds) -> dict:
    """The `data_class` tags and the tables that carry one. A source dataset and
    a proposed silver table carry none (data-modeling names no such class)."""
    words = dict(_context_terms(root))
    tags = [{"name": name, "displayName": _display(name),
             "description": _sentence(words.get(heading) or fallback, 300)}
            for name, heading, fallback in DATA_CLASSES]
    registered = _registered_names(root)
    kind_names = {fqn(SERVICE, MDM, MASTER_RECORDS, kind) for kind in kinds}
    marks = []
    for table in tables:
        name = _table_name(table)
        schema = table["databaseSchema"]
        if name in kind_names:
            tag = "master_data"
        elif schema == fqn(SERVICE, RDM, CODE_SETS):
            tag = "reference_data"
        elif name in registered:
            tag = "transaction_data"
        else:
            continue
        marks.append({"table": name, "tag": f"data_class.{tag}"})
    return {"classifications": [{"name": "data_class", "description": "The class of data a table holds.",
                                 "tags": tags}],
            "data_class_marks": sorted(marks, key=lambda item: item["table"])}


def _meaning(root: Path, policy: dict, tables: list[dict], lineage: list[dict]) -> dict:
    """Subject vocabulary and store certifications, without relationship facts."""
    rows = relationship_rows(root, policy)
    kinds = set((policy.get("kinds") or {}))
    ends = set()
    roots = []
    for row in rows:
        if row.get("parent_code"):
            continue
        roots.append(row)
        props = row.get("properties") or {}
        for code in (props.get("from") or []) + (props.get("to") or []):
            ends.add(code)
    names = sorted(kinds | ends)
    kind_tables = {fqn(SERVICE, MDM, MASTER_RECORDS, kind): kind for kind in kinds}
    words = {heading: _sentence(description.split("Avoid:")[0], 240)
             for heading, description in _context_terms(root)}
    domains = []
    for name in names:
        display = _display(name)
        description = words.get(f"{display} Identity") or words.get(display)
        if not description and name in kinds:
            description = f"One {display} in the master data."
        if not description:
            description = f"A {display} that a relationship can point to."
        domains.append({"name": name, "displayName": display, "description": description,
                        "domainType": "Source-aligned"})
    by_display = sorted(domains, key=lambda domain: len(domain["displayName"]), reverse=True)

    def glossary_of(heading: str) -> str | None:
        """The glossary of the domain a CONTEXT.md term names; none for a word
        that is no entity (a platform word, a data class, silver data)."""
        if KIND_HOME.get(heading) in names:
            return KIND_HOME[heading]
        for domain in by_display:
            display = domain["displayName"]
            if heading == display or heading == f"{display} Identity" or heading.startswith(display + " "):
                return domain["name"]
        return None

    terms = [{"name": heading, "displayName": heading, "description": description,
              "glossary": home} for heading, description in _context_terms(root)
             if (home := glossary_of(heading)) and not heading.endswith(" Profile")]
    by_term = {term["name"]: term for term in terms}
    for row in roots:
        home = next(iter((row.get("properties") or {}).get("from") or []), None)
        if home not in names:
            continue
        by_term[row["code"]] = {
            "name": row["code"], "displayName": row.get("label") or row["code"],
            "description": _type_text(row, rows), "glossary": home}
    membership: dict[str, set[str]] = defaultdict(set)
    for name, kind in kind_tables.items():
        membership[name].add(kind)
    for edge in lineage:
        if edge["to"] in kind_tables:
            membership[edge["from"]].add(kind_tables[edge["to"]])
    present = {_table_name(table) for table in tables}
    configured = _catalog_products(root)["products"]
    for table in tables:
        for product in configured.values():
            if table["name"] in (product.get("tables") or []):
                membership[_table_name(table)].add(product["domain"])
    memberships = [{"table": name, "domains": sorted(domains_)} for name, domains_ in sorted(membership.items()) if name in present and domains_]
    certifications = []
    for table in tables:
        name = _table_name(table)
        store = _store(name)
        if store in (MDM, RDM):
            certifications.append({"table": name, "tag": GOLD})
        elif store == SILVER:
            certifications.append({"table": name, "tag": SILVER_MARK})
    glossaries = [{"name": domain["name"], "displayName": domain["displayName"], "description":
                   "The words for this subject, taken from the platform glossary. A projection. Not an approval.",
                   "domains": [domain["name"]]} for domain in domains]
    identity_of = {}
    by_glossary: dict[str, list[dict]] = defaultdict(list)
    for term in by_term.values():
        by_glossary[term["glossary"]].append(term)
    for domain in domains:
        display = domain["displayName"]
        in_glossary = by_glossary.get(domain["name"]) or []
        chosen = next((term for name in (f"{display} Identity", display)
                       for term in in_glossary if term["name"] == name), None)
        if chosen is None and len(in_glossary) == 1:
            chosen = in_glossary[0]
        if chosen is not None:
            identity_of[domain["name"]] = f"{chosen['glossary']}.{quote(chosen['name'])}"
    def subject_assets(domain: str) -> list[str]:
        prefix = fqn(SERVICE, MDM, MASTER_RECORDS, domain)
        return sorted(name for name, domains_ in membership.items()
                      if domain in domains_ and (name == prefix or f".{SOURCES}." in name) and name in present)
    products = []
    for name, product in configured.items():
        domain = product["domain"]
        if domain not in {item["name"] for item in domains}:
            raise CatalogError(f"Data product {name} names {domain}, which is not a published domain")
        if product.get("master"):
            assets = subject_assets(domain)
            inputs = [asset for asset in assets if f".{SOURCES}." in asset]
        else:
            assets = sorted(asset for asset in membership if asset.endswith(tuple(product["tables"]))
                            and domain in membership[asset])
            inputs = [asset for asset in assets if asset.endswith(tuple(product.get("inputs") or []))]
        products.append({"name": name, "displayName": product["display_name"], "domains": [domain],
                         "dataProductType": product["type"], "description": product["description"],
                         "tables": assets, "inputs": inputs})
    for product in products:
        identity = identity_of.get(product["domains"][0])
        product["tags"] = [identity] if identity else []
    return {"domains": domains, "glossaries": glossaries,
            **_data_classes(root, tables, kinds),
            "glossary_terms": [by_term[name] for name in sorted(by_term)],
            "memberships": memberships, "certifications": certifications,
            "domain_lineage": [], "glossary_relations": [],
            "glossary_relation_types": [],
            "products": products}


def _rule_text(kind: str, rule: dict, version: str, path: str) -> str:
    parts = [str(rule["why"])] if rule.get("why") else []
    parts.append("Correction, not a check. It changes a value. It is not a test result."
                 if kind == "fix" else
                 "Configured check. The catalog stores the definition only. It does not record a pass or a fail.")
    parts.append(f"Id `{rule.get('id')}`.")
    if rule.get("test"):
        parts.append(f"Test `{rule['test']}`.")
    if rule.get("check"):
        parts.append(f"Check `{rule['check']}`.")
    if rule.get("value"):
        parts.append(f"Value `{rule['value']}`.")
    if rule.get("column"):
        parts.append(f"Column `{rule['column']}`.")
    if rule.get("on_fail"):
        parts.append(f"On fail: {rule['on_fail']}.")
    if rule.get("args"):
        parts.append("Arguments: " + json.dumps(rule["args"], sort_keys=True, ensure_ascii=False))
    if version:
        parts.append(f"Rules version `{version}`.")
    parts.append(f"Rules file `{path}`.")
    return " ".join(parts)


def _quality_case(table: str, columns: set[str], code: str, kind: str, rule: dict, version: str, path: str) -> dict:
    column = rule.get("column")
    if column in columns:
        link = f"<#E::table::{table}::columns::{column}>"
        definition = "edgartools-configured-column-check"
    else:
        link = f"<#E::table::{table}>"
        definition = "edgartools-configured-table-check"
    return {"name": f"{code}.{rule['id']}", "displayName": rule["id"], "description": _rule_text(kind, rule, version, path),
            "testDefinition": definition, "entityLink": link, "kind": kind}


INGESTION_BOT = "ingestion-bot"

def _quality(root: Path, tables: list[dict], sources: dict[Path, dict]) -> dict:
    """Configured checks and fixes. A profile proposal is not a case, and a
    case has no pass or fail result. A kind's identifier limits are not cases: the merge enforces them and no load
    reports a result for them."""
    by_name = {_table_name(table): table for table in tables}
    cases = []
    for path, body in sources.items():
        source = body.get("source") or path.parent.name
        for code, entry in sorted((body.get("dataset_contracts") or {}).items()):
            quality = ((entry.get("contract") or {}).get("quality") or {})
            table_name = fqn(SERVICE, SOURCES, source, code)
            table = by_name.get(table_name)
            if not table or not quality:
                continue
            columns = {column["name"] for column in table["columns"]}
            version, rules_path = quality.get("version") or "", _location(root, path.parent.joinpath("quality.yaml"))
            for kind, key in (("check", "dq_checks"), ("fix", "fixes")):
                for rule in quality.get(key) or []:
                    cases.append(_quality_case(table_name, columns, code, kind, rule, version, rules_path))
    for path, spec in _silver_specs(root):
        table_name = fqn(SERVICE, SILVER, _silver_key(root, path), spec["table"])
        table = by_name.get(table_name)
        if not table:
            continue
        columns = {column["name"] for column in table["columns"]}
        rules_path = _location(root, path)
        for rule in spec.get("dq_checks") or []:
            cases.append(_quality_case(table_name, columns, spec["table"], "check", rule, "", rules_path))
    definitions = [
        {"name": "edgartools-configured-table-check", "displayName": "Configured table check",
         "description": "A check or a correction from the rules. OpenMetadata does not execute it.",
         "entityType": "TABLE", "testPlatforms": ["Other"]},
        {"name": "edgartools-configured-column-check", "displayName": "Configured column check",
         "description": "A check on one column from the rules. OpenMetadata does not execute it.",
         "entityType": "COLUMN", "testPlatforms": ["Other"]}]
    return {"quality_definitions": definitions, "quality_cases": cases}


def plan(root: Path | None = None) -> dict:
    """The whole catalog the rules under `root` describe, sorted, so the same
    rules always give the same plan."""
    root = root or files.ROOT
    policy = files.policy(root)
    kinds = policy.get("kinds") or {}
    bodies = {path: files.load_source(path) for path in sorted(files.sources_root(root).glob("*/source.yaml"))}
    by_kind = winners(policy, root, bodies)
    schemas, tables, lineage = [], [], []
    profiles = _profiles_of(root)
    identifiers = _identifier_words(root)
    field_words = _field_words(root)
    for kind, fields in field_words.items():
        stale = sorted(set(fields) - set(by_kind.get(kind, {}))) if kind in kinds else sorted(fields)
        if stale:
            raise CatalogError(f"{files.sources_root(root) / FIELDS}: {kind} has no field {stale[0]}")
    silver_schemas, profiled, profiled_lineage = _profiles(root)
    tables += profiled
    lineage += profiled_lineage
    # A feed captures one bronze family; a source that declares no feed of its own
    # reads the files of each feed that captures its family (a second kind from
    # another source's files).
    captured: dict[str, list[tuple[str, str]]] = {}
    for path, body in bodies.items():
        for feed, spec in _feeds(body):
            if spec.get("family"):
                captured.setdefault(spec["family"], []).append((body.get("source") or path.parent.name, feed))
    for path, body in bodies.items():
        source = body.get("source") or path.parent.name
        mdm = body.get("dataset_contracts") or {}
        schemas.append({"name": source, "database": fqn(SERVICE, SOURCES),
                        "description": f"The source `{source}`: sources/{path.parent.name}/."
                                       + _profile_text(profiles.get(source))})
        for feed, spec in _feeds(body):
            required = (spec.get("completeness") or {}).get("required") or []
            columns = [{"name": key, "dataType": TEXT, "description": "Names one captured file."}
                       for key in spec.get("scope") or []]
            columns += [{"name": key, "dataType": TEXT, "description": "Must be present in a captured file."}
                        for key in required if key not in (spec.get("scope") or [])]
            tables.append({"name": feed, "databaseSchema": fqn(SERVICE, SOURCES, source), "columns": columns,
                           "description": f"Feed `{feed}`: the {spec.get('family')} files captured from "
                                          + ", ".join(spec.get("url_prefixes") or []) + "."})
            for code in spec.get("datasets") or []:
                if code in mdm:
                    lineage.append({"from": fqn(SERVICE, SOURCES, source, feed),
                                    "to": fqn(SERVICE, SOURCES, source, code), "columns": [],
                                    "description": f"Dataset `{code}` reads the files feed `{feed}` captures."})
        family = (body.get("bronze") or {}).get("family")
        for owner, feed in (captured.get(family, []) if family and not _feeds(body) else []):
            for code in sorted(mdm):
                lineage.append({"from": fqn(SERVICE, SOURCES, owner, feed),
                                "to": fqn(SERVICE, SOURCES, source, code), "columns": [],
                                "description": f"Dataset `{code}` reads the {family} files feed `{feed}` "
                                               f"of `{owner}` captures."})
        for code, entry in sorted(mdm.items()):
            contract = entry.get("contract") or {}
            fills = {kind: {f for f, (sources, _) in by_field.items() if code in sources}
                     for kind, by_field in by_kind.items()}
            table, edges = _dataset(source, code, contract, _kinds(contract.get("adapter") or {}, set(kinds)),
                                    fills, _classified(kinds, code), identifiers, field_words)
            tables.append(table)
            lineage += edges
    for kind, rules in sorted(kinds.items()):
        order = (rules.get("defaults") or {}).get("sources") or []
        columns = []
        for field, (sources, row) in sorted(by_kind.get(kind, {}).items()):
            _, _, which, at = row
            filled = ", then ".join(s for s in sources) or "no dataset yet"
            words = field_words.get(kind, {}).get(field)
            columns.append({"name": field, "dataType": TEXT, "description":
                            (f"{words} " if words else "") + f"Filled by {filled}: the first with a value wins. "
                            f"Rule: {which} (rules/{at})."})
        tables.append({"name": kind, "displayName": _display(kind),
                       "databaseSchema": fqn(SERVICE, MDM, MASTER_RECORDS), "columns": columns,
                       "description": f"One {_display(kind)} in the master data. "
                                      "The first dataset with a value fills each field."
                                      + _kind_profile_text(kind, profiles)})
    held = inventory.build(root, bodies)  # what the rules say about each dataset; the catalog only shows it
    owners = {dataset["key"]: dataset["owner"] for dataset in held["datasets"] if dataset["owner"]}
    providers = _providers(root, bodies)
    pipelines = _pipelines(root, bodies, providers)
    pipeline_services = _pipeline_services(pipelines, root, providers)
    governed_tables, governed_lineage, service_lineage = _governed(pipelines, tables, lineage, root, captured, bodies)
    tables += governed_tables
    lineage += governed_lineage
    found = {
        "service": {"name": SERVICE, "serviceType": "CustomDatabase",
                    "description": "The Data Catalog, published one way from the rules; change the rules, "
                                   f"not this catalog. Rules digest: `{rules_digest(root)}`."},
        "databases": [
            {"name": SOURCES, "service": SERVICE, "description": "Every source: its feeds and datasets."},
            {"name": MDM, "service": SERVICE, "description": "MDM: every kind and its fields."},
            *([{"name": SILVER, "service": SERVICE,
                "description": "Silver: every registered or profiled table and its fields, with their data quality rules."},
               {"name": RDM, "service": SERVICE, "description": "RDM: the code sets the profiled data needs."}]
              if silver_schemas else [])],
        "schemas": _owned(schemas + [{"name": MASTER_RECORDS, "database": fqn(SERVICE, MDM),
                               "description": "The kinds MDM masters."}]
                   + silver_schemas
                   + ([{"name": CODE_SETS, "database": fqn(SERVICE, RDM), "description": "Code sets, by name."}]
                      if silver_schemas else []), owners),
        "tables": tables,
        "teams": [{"name": team, "displayName": team.replace("-", " ").title(), "teamType": "Group",
                   "description": "Owns the datasets whose rules name it as owner."}
                  for team in sorted(set(owners.values()))],
        "lineage": lineage,
        "pipeline_services": pipeline_services,
        "retired_pipeline_service": PIPELINES_SERVICE,
        "pipelines": pipelines,
        "service_lineage": service_lineage,
        "profiles": [mark for mark in _profile_marks(profiles)
                     if mark["table"] in {_table_name(table) for table in tables}],
        **_meaning(root, policy, tables, lineage),
        **_quality(root, tables, bodies),
    }
    return _with_certified(found, held)


CERTIFIED_TAG = "governance.Certified"


def _with_certified(found: dict, held: dict) -> dict:
    """The steward's sign-off as its own tag (never the Gold or Silver mark of `certifications`), on the silver tables
    each source's `certified` entry names."""
    planned = {_table_name(table) for table in found["tables"]}
    signed_off = [(dataset["key"], table) for dataset in held["datasets"]
                  for table in (dataset["certified"] or {}).get("tables") or []]
    marks = sorted({f"{fqn(SERVICE, SILVER, source)}.{quote(table)}" for source, table in signed_off} & planned)
    governance = {"name": "governance", "description": "What a steward has decided about a dataset.",
                  "tags": [{"name": "Certified", "displayName": "Certified",
                            "description": "A steward signed this dataset off as a Governed Dataset: described, owned, "
                                           "labelled, with lineage and quality rules. It is not the Gold or Silver mark."}]}
    return {**found, "classifications": [*(found.get("classifications") or []), governance],
            "certified_marks": [{"table": name, "tag": CERTIFIED_TAG} for name in marks],
            "certified_tables": sorted({table for _, table in signed_off})}


def plan_counts(plan: dict) -> dict:
    """Configured catalog counts, kept separate from send and readback results."""
    return {
        "domains": len(plan.get("domains") or []),
        "glossaries": len(plan.get("glossaries") or []),
        "glossary_terms": len(plan.get("glossary_terms") or []),
        "assets": len(plan.get("tables") or []),
        "quality_definitions": len(plan.get("quality_definitions") or []),
        "quality_cases": len(plan.get("quality_cases") or []),
        "products": len(plan.get("products") or []),
        "pipelines": sum(not _is_step(pipeline) for pipeline in plan.get("pipelines") or []),
        "lineage_steps": sum(_is_step(pipeline) for pipeline in plan.get("pipelines") or []),
        "pipeline_services": len(plan.get("pipeline_services") or []),
        "lineage": {
            "table": len(plan.get("lineage") or []),
            "pipeline": len(plan.get("service_lineage") or []),
            "domain": len(plan.get("domain_lineage") or []),
            "glossary": len(plan.get("glossary_relations") or []),
        },
    }


def endpoint_identity(url: str | None) -> str | None:
    """Return only scheme and host; never echo credentials, path or query data."""
    if not url:
        return None
    try:
        parsed = urlsplit(url)
        host = parsed.hostname
        port = parsed.port
    except ValueError:
        return "configured endpoint"
    if not host:
        return "configured endpoint"
    if ":" in host:
        host = f"[{host}]"
    authority = host + (f":{port}" if port is not None else "")
    scheme = parsed.scheme or "https"
    return f"{scheme}://{authority}"


# --- publishing -------------------------------------------------------------------

class CatalogError(RuntimeError):
    """The catalog server refused a request."""


Call = Callable[..., Any]  # call(method, path, body=None, params=None) -> the JSON answer, or None if not found


def connect(url: str, token: str) -> Call:
    """Requests to one OpenMetadata server's API, as a bot. The token goes in
    a header only; errors omit response bodies, which may echo credentials."""
    base = url.rstrip("/") + "/api/v1"

    def call(method: str, path: str, body: Any = None, params: dict | None = None) -> Any:
        query = "?" + urlencode(params) if params else ""
        request = Request(base + path + query, method=method,
                          data=None if body is None else json.dumps(body).encode(),
                          headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json-patch+json" if method == "PATCH" else "application/json"})
        try:
            with urlopen(request, timeout=120) as answer:
                text = answer.read()
        except HTTPError as error:
            if error.code == 404 and method in ("GET", "DELETE"):
                return None
            raise CatalogError(f"{method} {path}: HTTP {error.code}") from None
        except URLError:
            raise CatalogError(f"{method} {path}: the catalog server did not answer") from None
        try:
            return json.loads(text) if text else None
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise CatalogError(f"{method} {path}: invalid JSON response") from None

    return call


def _listed(call: Call, path: str, params: dict, service: str = SERVICE) -> list[dict]:
    """Every entity the server lists, page by page, keeping only those inside
    our own service: a publish never touches another service, even when a
    server ignores the filter it was asked for."""
    found, after = [], None
    while True:
        page = call("GET", path, params={**params, "limit": 1000, **({"after": after} if after else {})}) or {}
        found += [e for e in page.get("data") or [] if e["fullyQualifiedName"].startswith(service + ".")]
        after = (page.get("paging") or {}).get("after")
        if not after:
            return found


def _description_equal(expected, actual):
    # The native Markdown API HTML-escapes characters once at rest.
    return expected == html.unescape(actual) if isinstance(expected, str) and isinstance(actual, str) else expected == actual


def _upsert(call: Call, endpoint: str, body: dict, expected_name: str | None = None) -> dict:
    """Reconcile rule-owned descriptions even when a bot PUT preserves them."""
    parent = body.get("databaseSchema") or body.get("database") or body.get("service")
    expected = expected_name or (parent + "." + quote(body["name"]) if parent else body["name"])
    answer = call("PUT", endpoint, body)
    if answer.get("fullyQualifiedName") != expected:
        kind = "table" if endpoint == "/tables" else "pipeline" if endpoint == "/pipelines" else endpoint
        raise CatalogError(f"The server named {kind} {expected} {answer.get('fullyQualifiedName')}")
    changes = []
    if "description" in body and not _description_equal(body["description"], answer.get("description")):
        changes.append({"op": "add", "path": "/description", "value": body["description"]})
    columns = {column["name"]: index for index, column in enumerate(answer.get("columns") or [])}
    for column in body.get("columns") or []:
        if column["name"] in columns and "description" in column:
            index = columns[column["name"]]
            if not _description_equal(column["description"], answer["columns"][index].get("description")):
                changes.append({"op": "add", "path": f"/columns/{index}/description", "value": column["description"]})
    if changes:
        updated = call("PATCH", endpoint + "/" + answer["id"], changes)
        if updated.get("fullyQualifiedName") != expected or updated.get("id") != answer["id"]:
            raise CatalogError(f"The server changed the identity of {expected}")
        answer = updated
    return answer


def _allow_several_domains(call: Call) -> None:
    """Permit configured multi-domain dataset memberships, preserving other rules."""
    page = call("GET", "/system/settings") or {}
    row = next((item for item in page.get("data") or [] if item.get("config_type") == "entityRulesSettings"), None)
    rules = ((row or {}).get("config_value") or {}).get("entitySemantics") or []
    changed = False
    for rule in rules:
        if rule.get("name") == "Multiple Domains are not allowed" and rule.get("enabled", True):
            rule["enabled"] = False
            changed = True
    if changed:
        call("PUT", "/system/settings", {"config_type": row["config_type"], "config_value": row["config_value"]})


def _validity_days(call: Call) -> int | None:
    page = call("GET", "/system/settings") or {}
    row = next((item for item in page.get("data") or [] if item.get("config_type") == "assetCertificationSettings"), None)
    period = ((row or {}).get("config_value") or {}).get("validityPeriod") or ""
    if period.startswith("P") and period.endswith("D") and period[1:-1].isdigit():
        return int(period[1:-1])
    return None


def _case_fqn(case: dict) -> str:
    table = case["entityLink"].removeprefix("<#E::table::").split("::columns::")[0].removesuffix(">")
    column = case["entityLink"].split("::columns::", 1)[1].removesuffix(">") + "." if "::columns::" in case["entityLink"] else ""
    return f"{table}.{column}{quote(case['name'])}"


def _result_body(result: dict) -> dict:
    """An admitted quality outcome, as the server's test case result."""
    checked, failed = result["rows_checked"], result["rows_failed"]
    if (type(checked) is not int or type(failed) is not int or not 0 <= failed <= checked <= 2**63 - 1
            or result.get("on_fail") not in ("flag", "withhold", "exception")
            or result.get("status", "failed" if failed else "passed") not in ("passed", "failed", "unknown")):
        raise CatalogError(f"The result of {result.get('table')}.{result.get('check')} fails {failed} of {checked} rows")
    correlation = result.get("correlation")
    if correlation is not None and (not isinstance(correlation, str) or len(correlation) > 512):
        raise CatalogError("The quality result has an invalid load reference")
    detail = f"{failed} of {checked} evaluated rows failed ({result['on_fail']})."
    if result.get("status") == "unknown":
        unknown = result.get("rows_unknown", 0)
        if type(unknown) is not int or unknown < 0 or unknown > 2**63 - 1:
            raise CatalogError("The incomplete quality result has invalid unknown-row count")
        units_unknown = result.get("units_unknown", 0)
        if type(units_unknown) is not int or units_unknown < 0 or units_unknown > 2**63 - 1:
            raise CatalogError("The incomplete quality result has invalid unknown-unit count")
        detail = (f"Incomplete/unknown: {checked} verified rows evaluated, {unknown} rows not evaluated, "
                  f"{units_unknown} work units unconfirmed; {failed} failed.")
    if result.get("rule_version"):
        detail += f" Rule version: {result['rule_version']}."
    if correlation:
        detail += f" Load: {correlation}."
    status = result.get("status", "failed" if failed else "passed")
    if (status == "passed" and failed != 0) or (status == "failed" and failed == 0):
        raise CatalogError("The quality result status disagrees with its verified counts")
    return {"timestamp": _millis(result["at"]),
            "testCaseStatus": "Aborted" if status == "unknown" else ("Failed" if failed else "Success"),
            "result": detail,
            "passedRows": checked - failed, "failedRows": failed,
            "testResultValue": [{"name": "rowsChecked", "value": str(checked)},
                                {"name": "rowsFailed", "value": str(failed)}]}


def _millis(instant: str) -> int:
    parsed = datetime.datetime.fromisoformat(instant)
    return int((parsed if parsed.tzinfo else parsed.replace(tzinfo=datetime.timezone.utc)).timestamp() * 1000)


def _result_rows(results: dict) -> dict[str, list[dict]]:
    if not isinstance(results, dict):
        raise CatalogError("Quality results must be a map of catalog case names to results")
    rows = {}
    for name, result in results.items():
        values = result if isinstance(result, list) else [result]
        if not isinstance(name, str) or not values or any(not isinstance(value, dict) for value in values):
            raise CatalogError("Quality results contain an invalid case name or result list")
        try:
            timestamps = [_result_body(value)["timestamp"] for value in values]
        except (KeyError, TypeError) as error:
            raise CatalogError("Quality results have a missing or invalid field") from error
        if len(timestamps) != len(set(timestamps)):
            raise CatalogError("Quality results repeat a case timestamp")
        rows[name] = values
    return rows


def _result_history(call: Call, case: dict, result: dict) -> list[dict]:
    timestamp = _millis(result["at"])
    answer = call("GET", "/dataQuality/testCases/testCaseResults/" + escape(_case_fqn(case), safe=""),
                  params={"startTs": timestamp, "endTs": timestamp}) or {}
    return [row for row in answer.get("data") or [] if row.get("timestamp") == timestamp]


def _same_result(actual: dict, expected: dict) -> bool:
    fields = ("timestamp", "testCaseStatus", "result", "passedRows", "failedRows", "testResultValue")
    return tuple(actual.get(field) for field in fields) == tuple(expected.get(field) for field in fields)


def publish_results(plan: dict, call: Call, results: dict) -> int:
    """Send each result as its case's test result; the number of writes made."""
    cases = {case["name"]: case for case in plan.get("quality_cases") or []}
    result_rows = _result_rows(results)
    unknown = set(result_rows) - set(cases)
    if unknown:
        raise CatalogError("Quality results have no planned catalog case")
    sent = 0
    for case in plan.get("quality_cases") or []:
        for result in result_rows.get(case["name"], []):
            wanted = _result_body(result)
            held = _result_history(call, case, result)
            if held:
                if len(held) == 1 and _same_result(held[0], wanted):
                    continue  # replay of the identical run result is idempotent
                if len(held) != 1:
                    raise CatalogError("OpenMetadata has duplicate quality results at the planned timestamp")
                path = ("/dataQuality/testCases/testCaseResults/" + escape(_case_fqn(case), safe="")
                        + f"/{wanted['timestamp']}")
                call("PATCH", path, [
                    {"op": "add", "path": f"/{field}", "value": wanted[field]}
                    for field in ("testCaseStatus", "result", "passedRows", "failedRows", "testResultValue")
                ])
                sent += 1
                corrected = _result_history(call, case, result)
                if len(corrected) != 1 or not _same_result(corrected[0], wanted):
                    raise CatalogError("quality result readback mismatch after one permitted correction")
                continue
            path = "/dataQuality/testCases/testCaseResults/" + escape(_case_fqn(case), safe="")
            call("POST", path, wanted)
            sent += 1
            posted = _result_history(call, case, result)
            if len(posted) == 1 and _same_result(posted[0], wanted):
                continue
            if len(posted) != 1:
                raise CatalogError("quality result readback mismatch after send; cannot safely resend")
            correction_path = path + f"/{wanted['timestamp']}"
            call("PATCH", correction_path, [
                {"op": "add", "path": f"/{field}", "value": wanted[field]}
                for field in ("testCaseStatus", "result", "passedRows", "failedRows", "testResultValue")
            ])
            sent += 1
            corrected = _result_history(call, case, result)
            if len(corrected) != 1 or not _same_result(corrected[0], wanted):
                raise CatalogError("quality result readback mismatch after one permitted correction")
    return sent


def _publish_classifications(plan: dict, call: Call) -> None:
    for classification in plan.get("classifications") or []:
        call("PUT", "/classifications", {"name": classification["name"],
                                         "description": classification["description"]})
        for tag in classification["tags"]:
            call("PUT", "/tags", {"classification": classification["name"], **tag})


def _publish_vocabulary(plan: dict, call: Call) -> None:
    _publish_classifications(plan, call)
    for domain in plan.get("domains") or []:
        _upsert(call, "/domains", domain)
    for glossary in plan.get("glossaries") or []:
        _upsert(call, "/glossaries", glossary)
    for term in plan.get("glossary_terms") or []:
        body = {key: term[key] for key in ("name", "displayName", "description", "glossary")}
        expected = f"{body['glossary']}.{quote(body['name'])}"
        answer = call("GET", "/glossaryTerms/name/" + escape(expected, safe=""),
                      params={"fields": "relatedTerms"})
        if answer is None:
            answer = call("PUT", "/glossaryTerms", body) or {}
        else:
            if answer.get("fullyQualifiedName") != expected or not answer.get("id"):
                raise CatalogError(f"The server returned an unexpected glossary term for {expected}")
            # PUT omits native relationship fields and can clear human curation.
            # Only these two vocabulary fields belong to the rules projection.
            changes = []
            for key in ("displayName", "description"):
                equal = (_description_equal(body[key], answer.get(key)) if key == "description"
                         else body[key] == answer.get(key))
                if not equal:
                    changes.append({"op": "add", "path": "/" + key, "value": body[key]})
            if changes:
                term_id = answer["id"]
                answer = call("PATCH", "/glossaryTerms/" + term_id, changes) or {}
                if answer.get("id") != term_id:
                    raise CatalogError(f"The server changed the identity of {expected}")
        if answer.get("fullyQualifiedName") != expected:
            raise CatalogError(f"The server named glossary term {expected} {answer.get('fullyQualifiedName')}")
        term["fullyQualifiedName"] = expected
        if answer.get("id"):
            term["id"] = answer["id"]
    if any(len(item["domains"]) > 1 for item in plan.get("memberships") or []):
        _allow_several_domains(call)


def _draft_terms(plan: dict, call: Call) -> None:
    """A term is Draft, never Approved. The create body has no status field (2.0.2 swagger),
    and later writes (the put, relations, tags on assets) put Approved back. A patch to one term
    also resets its related terms, so patch, read each status back and patch what is not Draft
    until none is. This is the last write of a publish; a repeat patch changes nothing."""
    ids = [term["id"] for term in plan.get("glossary_terms") or [] if term.get("id")]
    pending = list(ids)
    for _ in range(len(ids) + 1):  # each pass can reset at most the other terms, so this many passes settle it
        for term_id in pending:
            call("PATCH", f"/glossaryTerms/{term_id}", [{"op": "add", "path": "/entityStatus", "value": "Draft"}])
        pending = [term_id for term_id in ids
                   if (call("GET", f"/glossaryTerms/{term_id}") or {}).get("entityStatus") != "Draft"]
        if not pending:
            return
    raise CatalogError(f"The server keeps {len(pending)} glossary terms out of Draft")


def _publish_marks(plan: dict, call: Call, ids: dict[str, str]) -> None:
    days = _validity_days(call)
    now = int(time.time() * 1000)
    for item in plan.get("certifications") or []:
        if days is None or item["table"] not in ids:
            continue
        call("PATCH", f"/tables/{ids[item['table']]}", [{
            "op": "add", "path": "/certification",
            "value": {"tagLabel": {"tagFQN": item["tag"], "source": "Classification",
                                   "labelType": "Manual", "state": "Confirmed"},
                      "appliedDate": now, "expiryDate": now + days * 24 * 60 * 60 * 1000}}])
    for item in plan.get("data_class_marks") or []:
        if item["table"] in ids:
            call("PATCH", f"/tables/{ids[item['table']]}", [{
                "op": "add", "path": "/tags/-",
                "value": {"tagFQN": item["tag"], "source": "Classification",
                          "labelType": "Manual", "state": "Suggested"}}])
    for term in plan.get("glossary_terms") or []:
        table = term.get("table")
        if table not in ids:
            continue
        call("PATCH", f"/tables/{ids[table]}", [{
            "op": "add", "path": "/tags/-",
            "value": {"tagFQN": term["fullyQualifiedName"], "source": "Glossary",
                      "labelType": "Manual", "state": "Suggested"}}])




def _silver_tables(plan: dict) -> list[str]:
    prefix = fqn(SERVICE, SILVER) + "."
    return [_table_name(table) for table in plan["tables"] if table["databaseSchema"].startswith(prefix)]


def _certified_index(call: Call, name: str) -> int | None:
    """Where a table holds the Certified tag in its tags, or none."""
    held = call("GET", f"/tables/name/{escape(name, safe='')}", params={"fields": "tags"}) or {}
    tags = [tag.get("tagFQN") for tag in held.get("tags") or []]
    return tags.index(CERTIFIED_TAG) if CERTIFIED_TAG in tags else None


def _publish_certified(plan: dict, call: Call, ids: dict[str, str]) -> None:
    """Each silver table carries the Certified tag exactly when the rules sign it off."""
    wanted = {mark["table"] for mark in plan.get("certified_marks") or []}
    for name in _silver_tables(plan):
        at = _certified_index(call, name)
        if name in wanted and at is None:
            call("PATCH", f"/tables/{ids[name]}", [{
                "op": "add", "path": "/tags/-",
                "value": {"tagFQN": CERTIFIED_TAG, "source": "Classification", "labelType": "Manual", "state": "Confirmed"}}])
        elif name not in wanted and at is not None:
            call("PATCH", f"/tables/{ids[name]}", [{"op": "remove", "path": f"/tags/{at}"}])


def _compare_metadata(expected, actual, where: str, differences: list[str]) -> None:
    if where.endswith(".description") and isinstance(actual, str):
        actual = html.unescape(actual)
    if isinstance(expected, str) and isinstance(actual, dict) and "fullyQualifiedName" in actual:
        actual = actual["fullyQualifiedName"]
    if expected == [] and actual is None:
        actual = []
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            differences.append(where + ": missing object")
            return
        for key, value in expected.items():
            _compare_metadata(value, actual.get(key), where + "." + key, differences)
    elif isinstance(expected, list):
        if not isinstance(actual, list) or len(expected) != len(actual):
            differences.append(where + ": different list")
        else:
            for index, value in enumerate(expected):
                _compare_metadata(value, actual[index], f"{where}[{index}]", differences)
    elif expected != actual:
        differences.append(where + ": differs")


def _verify_owner(team: str | None, actual, where: str, call: Call, differences: list[str]) -> None:
    """A schema's owners as the server holds them: the planned team when the rules name one, and never the ingestion bot."""
    owners = (actual or {}).get("owners") or []
    if any(owner.get("name") == INGESTION_BOT for owner in owners):
        differences.append(f"{where}.owners: {INGESTION_BOT} is shown as owner")
    held = [(call("GET", "/teams/name/" + escape(team, safe="")) or {}).get("id")] if team else []
    if [owner.get("id") for owner in owners] != held:
        differences.append(f"{where}.owners: differs")


def _service_links(plan: dict, graph: dict) -> list[tuple[dict, dict]]:
    """The links of a lineage graph, each as (from, to), between our database service and our pipeline services.
    The server adds them on every lineage write under them. One database service holds every table, so each
    pipeline service points at it and back, which tells a steward nothing."""
    held = graph.get("nodes") or []
    held = list(held.values()) if isinstance(held, dict) else held
    nodes = {node["id"]: node for node in (item.get("entity", item) for item in [*held, graph.get("entity") or {}])
             if node.get("id")}
    database = plan["service"]["name"]
    ours = {service["name"] for service in plan.get("pipeline_services") or []}
    links = []
    for side in ("upstreamEdges", "downstreamEdges"):
        edges = graph.get(side) or []
        for edge in edges.values() if isinstance(edges, dict) else edges:
            ends = [edge.get("fromEntity"), edge.get("toEntity")]
            ends = [nodes.get(end.get("id") if isinstance(end, dict) else end) for end in ends]
            if all(ends):
                names = {end.get("name") for end in ends}
                if database in names and names - {database} <= ours and len(names) == 2:
                    links.append((ends[0], ends[1]))
    return links


def _stored_service_links(plan: dict, call: Call) -> list[tuple[dict, dict]]:
    graph = call("GET", "/lineage/databaseService/name/" + escape(plan["service"]["name"], safe=""),
                 params={"upstreamDepth": 1, "downstreamDepth": 1}) or {}
    return _service_links(plan, graph)


def _shown_service_links(plan: dict, call: Call) -> list[tuple[dict, dict]]:
    """The links the lineage page's service view shows: it reads the server's search index, not the stored links."""
    return _service_links(plan, call("GET", "/lineage/getPlatformLineage", params={"view": "service"}) or {})


def _remove_service_links(plan: dict, call: Call) -> int:
    """Delete the service links one at a time, each only after the page has dropped the one before it: the server
    updates its search index later, and back-to-back deletes lose all but some of those updates."""
    links = _stored_service_links(plan, call)
    for source, target in links:
        call("DELETE", f"/lineage/{source['type']}/{source['id']}/{target['type']}/{target['id']}")
        for _ in range(20):
            if (source["id"], target["id"]) not in {(a["id"], b["id"]) for a, b in _shown_service_links(plan, call)}:
                break
            time.sleep(0.5)
        else:
            raise CatalogError(f"The lineage page still shows {source['name']} -> {target['name']}: publish again")
    return len(links)


def _pipeline_projection_differences(plan: dict, call: Call, tables: set[str],
                                     statuses: dict[str, dict] | None = None) -> list[str]:
    differences = []

    def compare(expected, actual, where):
        _compare_metadata(expected, actual, where, differences)

    services = {service["name"]: service for service in plan.get("pipeline_services") or []}
    pipelines = plan.get("pipelines") or []
    expected_by_service = defaultdict(set)
    for pipeline in pipelines:
        expected_by_service[pipeline["service"]].add(fqn(pipeline["service"], pipeline["name"]))
    for name, service in services.items():
        compare(service, call("GET", "/services/pipelineServices/name/" + escape(name, safe="")),
                "pipeline_service." + name)
        listed = _listed(call, "/pipelines", {"service": name}, name)
        if {row["fullyQualifiedName"] for row in listed} != expected_by_service[name]:
            differences.append("pipelines in " + name + ": different membership")

    known = set(tables) | {fqn(pipeline["service"], pipeline["name"]) for pipeline in pipelines}
    planned_edges: dict[str, dict[tuple[bool, str], dict]] = defaultdict(dict)
    for edge in plan.get("service_lineage") or []:
        if "next" in edge:
            planned_edges[edge["pipeline"]][(False, edge["next"])] = edge
            planned_edges[edge["next"]][(True, edge["pipeline"])] = edge
        else:
            planned_edges[edge["pipeline"]][(bool(edge.get("inbound")), edge["table"])] = edge
    for pipeline in pipelines:
        pipeline_fqn = fqn(pipeline["service"], pipeline["name"])
        actual_pipeline = call("GET", "/pipelines/name/" + escape(pipeline_fqn, safe=""),
                               params={"fields": "displayName,tasks,pipelineStatus"}) or {}
        if actual_pipeline.get("fullyQualifiedName") != pipeline_fqn:
            differences.append(pipeline_fqn + ": missing or differently named pipeline")
        compare(pipeline, actual_pipeline, pipeline_fqn)
        if statuses and pipeline_fqn in statuses and not _status_contains(
                statuses[pipeline_fqn], actual_pipeline.get("pipelineStatus")):
            differences.append(pipeline_fqn + ": pipeline status differs")

        graph = call("GET", "/lineage/pipeline/name/" + escape(pipeline_fqn, safe=""),
                     params={"upstreamDepth": 1, "downstreamDepth": 1}) or {}
        entity = graph.get("entity") if isinstance(graph.get("entity"), dict) else {}
        nodes = [entity, *(graph.get("nodes") or [])]
        fqn_by_id = {node["id"]: node["fullyQualifiedName"] for node in nodes
                     if isinstance(node, dict) and node.get("id") and node.get("fullyQualifiedName")}
        actual_edges = {}
        for inbound, listed, here, there in ((False, "downstreamEdges", "fromEntity", "toEntity"),
                                             (True, "upstreamEdges", "toEntity", "fromEntity")):
            for edge in graph.get(listed) or []:
                if edge.get(here) != entity.get("id"):
                    continue
                table = fqn_by_id.get(edge.get(there))
                if table in known:
                    actual_edges[(inbound, table)] = edge
        expected_edges = planned_edges.get(pipeline_fqn, {})
        if set(actual_edges) != set(expected_edges):
            differences.append(pipeline_fqn + ": different pipeline lineage")
        for key in actual_edges.keys() & expected_edges.keys():
            details = actual_edges[key].get("lineageDetails") or {}
            where = pipeline_fqn + (".lineage.from." if key[0] else ".lineage.to.") + key[1]
            compare(expected_edges[key]["description"], details.get("description"), where + ".description")
            compare("PipelineLineage", details.get("source"), where + ".source")
    return differences


def _pipeline_status(call: Call, name: str) -> dict | None:
    answer = call("GET", "/pipelines/name/" + escape(name, safe=""),
                  params={"fields": "pipelineStatus"}) or {}
    return answer.get("pipelineStatus")


def _status_contains(expected: dict, actual: dict | None) -> bool:
    if not isinstance(actual, dict):
        return False
    for key, value in expected.items():
        held = actual.get(key)
        if isinstance(value, dict):
            if not _status_contains(value, held):
                return False
        elif isinstance(value, list):
            if (not isinstance(held, list) or len(value) != len(held)
                    or any(not _status_contains(wanted, found)
                           if isinstance(wanted, dict) else wanted != found
                           for wanted, found in zip(value, held))):
                return False
        elif value != held:
            return False
    return True


def pipeline_status_from_bookkeeping(plan: dict, root: Path, snapshot: dict) -> dict:
    """Map one Bookkeeping run view to the configured target Pipeline."""
    if not isinstance(snapshot, dict):
        raise CatalogError("Bookkeeping returned an invalid run status")
    run = snapshot.get("run")
    submission = run.get("submission") if isinstance(run, dict) else None
    if not isinstance(submission, dict):
        raise CatalogError("Bookkeeping returned an invalid run status")
    kind, owner, target = submission.get("kind"), submission.get("name"), submission.get("target")
    raw_run_id, state = run.get("run_id"), run.get("state")
    try:
        run_id = str(UUID(str(raw_run_id)))
    except (TypeError, ValueError, AttributeError):
        run_id = ""
    if (not run_id or not isinstance(owner, str) or not owner or not isinstance(target, str)
            or not target or kind not in ("source", "pipeline")
            or state not in ("running", "waiting", "blocked", "complete", "abandoned")):
        raise CatalogError("Bookkeeping returned an invalid run status")
    root = Path(root)
    matches = []
    for pipeline in plan.get("pipelines") or []:
        if _is_step(pipeline):
            continue
        relative = Path(pipeline["pipelineLocation"])
        folder = relative.parts[0] if relative.parts else None
        pipeline_scope = "source" if folder == "sources" else "pipeline" if folder == "pipelines" else None
        path = _file(root, relative.as_posix())
        if pipeline_scope != kind:
            continue
        if pipeline["name"].rsplit(":", 1)[-1] != target:
            continue
        body = files.load_source(path) if kind == "source" else files.load(path)
        target_map = (body.get("bookkeeping") or {}).get("targets") or {}
        if target not in target_map:
            continue
        configured_owner = (body.get("source") or path.parent.name) if kind == "source" else body.get("pipeline")
        if configured_owner == owner:
            matches.append(pipeline)
    if len(matches) != 1:
        raise CatalogError("Bookkeeping run target has no unique planned Pipeline")

    pipeline = matches[0]
    task_names = {task["name"] for task in pipeline.get("tasks") or []}
    failed_steps = snapshot.get("failed_steps")
    if (not isinstance(failed_steps, list)
            or any(not isinstance(step, str) or step not in task_names for step in failed_steps)):
        raise CatalogError("Bookkeeping failure steps do not match the target Pipeline")
    failed_steps = set(failed_steps)
    if state == "complete" and failed_steps:
        raise CatalogError("A complete Bookkeeping run cannot have retryable failed steps")
    status = {"timestamp": int(time.time() * 1000),
              "executionStatus": {"complete": "Successful", "abandoned": "Failed"}.get(state, "Pending"),
              "executionId": run_id}
    if state != "complete" and failed_steps:
        status["taskStatus"] = [{"name": task, "executionStatus": "Failed"}
                                for task in sorted(failed_steps)]
        status["error"] = {
            "errorType": "BookkeepingAttemptFailure",
            "errorMessage": "A Bookkeeping attempt failed; inspect Bookkeeping for run details.",
            "failedTask": sorted(failed_steps)[0],
        }
    return {"pipeline": fqn(pipeline["service"], pipeline["name"]), "status": status}


def publish_pipeline_status(plan: dict, call: Call, update: dict) -> dict:
    """Update one existing target Pipeline through OpenMetadata's run-status API."""
    name, status = update.get("pipeline"), update.get("status")
    planned = {fqn(pipeline["service"], pipeline["name"]) for pipeline in plan.get("pipelines") or []}
    if name not in planned or not isinstance(status, dict):
        raise CatalogError("Bookkeeping status does not name a planned Pipeline")
    entity = call("GET", "/pipelines/name/" + escape(name, safe=""), params={"fields": "pipelineStatus"})
    if not isinstance(entity, dict) or entity.get("fullyQualifiedName") != name:
        raise CatalogError("Bookkeeping target Pipeline is not published")
    call("PUT", "/pipelines/" + escape(name, safe="") + "/status", status)
    if not _status_contains(status, _pipeline_status(call, name)):
        raise CatalogError("Bookkeeping Pipeline status readback did not match")
    return {"pipeline": name, "status": status}


def publish(plan: dict, call: Call, draft_terms: bool = False, results: dict | None = None) -> dict:
    """Make the catalog equal to `plan`: create or update everything it names,
    then delete, inside its own service only, the tables, schemas and lineage
    it no longer names. Publishing the same plan again changes nothing."""
    requested_results = _result_rows(results or {})
    planned_cases = {case["name"] for case in plan.get("quality_cases") or []}
    if set(requested_results) - planned_cases:
        raise CatalogError("Quality results have no planned catalog case")
    _upsert(call, "/services/databaseServices", plan["service"])
    _publish_vocabulary(plan, call)
    for database in plan["databases"]:
        _upsert(call, "/databases", database)
    teams = {team["name"]: _upsert(call, "/teams", team)["id"] for team in plan.get("teams") or []}
    for schema in plan["schemas"]:
        body = {key: value for key, value in schema.items() if key != "owner"}
        if "owner" in schema:
            body["owners"] = [{"id": teams[schema["owner"]], "type": "team"}] if schema["owner"] else []
        saved = _upsert(call, "/databaseSchemas", body)
        if "owner" in schema and not schema["owner"]:  # a PUT never clears an owner: remove what the rules no longer name
            held = call("GET", "/databaseSchemas/name/" + escape(saved["fullyQualifiedName"], safe=""),
                        params={"fields": "owners"}) or {}
            for index in reversed(range(len(held.get("owners") or []))):
                call("PATCH", f"/databaseSchemas/{saved['id']}", [{"op": "remove", "path": f"/owners/{index}"}])
    ids = {}  # a planned table's name -> its id
    domains_of = {item["table"]: item["domains"] for item in plan.get("memberships") or []}
    for table in plan["tables"]:
        body = dict(table)
        name = f"{table['databaseSchema']}.{quote(table['name'])}"
        if name in domains_of:
            body["domains"] = domains_of[name]
        name, answer = name, _upsert(call, "/tables", body)
        if answer["fullyQualifiedName"] != name:  # lineage names columns by this name
            raise CatalogError(f"The server named table {name} {answer['fullyQualifiedName']}")
        ids[name] = answer["id"]
    for mark in plan.get("profiles") or []:
        if mark["table"] in ids:
            call("PUT", f"/tables/{ids[mark['table']]}/tableProfile", {"tableProfile": {
                "timestamp": mark["timestamp"], "rowCount": mark["rowCount"], "columnCount": mark["columnCount"]}})
    for definition in plan.get("quality_definitions") or []:
        _upsert(call, "/dataQuality/testDefinitions", definition)
    for case in plan.get("quality_cases") or []:
        body = {key: case[key] for key in ("name", "displayName", "description", "testDefinition", "entityLink")}
        answer = call("PUT", "/dataQuality/testCases", body) or {}
        expected = _case_fqn(case)
        if answer.get("fullyQualifiedName") != expected:
            raise CatalogError(f"The server named quality case {expected} {answer.get('fullyQualifiedName')}")
    quality_results_sent = publish_results(plan, call, results or {})
    _publish_marks(plan, call, ids)
    _publish_certified(plan, call, ids)
    for product in plan.get("products") or []:
        body = {key: product[key] for key in ("name", "displayName", "description", "domains", "dataProductType")}
        body["tags"] = [{"tagFQN": tag, "source": "Glossary", "labelType": "Manual", "state": "Suggested"}
                        for tag in product.get("tags") or []]
        answer = call("PUT", "/dataProducts", body) or {}
        if answer.get("fullyQualifiedName") not in (None, product["name"]):
            raise CatalogError(f"The server named data product {product['name']} {answer.get('fullyQualifiedName')}")
        assets = [{"id": ids[table], "type": "table"} for table in product["tables"] if table in ids]
        if assets:
            call("PUT", f"/dataProducts/{escape(product['name'], safe='')}/assets/add",
                 {"assets": assets, "dryRun": False})
        inputs = [{"id": ids[table], "type": "table"} for table in product.get("inputs") or [] if table in ids]
        if inputs:
            call("PUT", f"/dataProducts/{escape(product['name'], safe='')}/inputPorts/add",
                 {"assets": inputs, "dryRun": False})
    pipeline_ids = {}
    pipeline_statuses = {}
    pipeline_services = plan.get("pipeline_services") or []
    retired_service = plan.get("retired_pipeline_service")
    retired_services = [retired_service] if retired_service else []
    for service in pipeline_services:
        _upsert(call, "/services/pipelineServices", service)
    for pipeline in plan.get("pipelines") or []:
        name = fqn(pipeline["service"], pipeline["name"])
        status = _pipeline_status(call, name)
        if status is None:
            for retired_service in retired_services:
                old_name = fqn(retired_service, pipeline["name"])
                status = _pipeline_status(call, old_name)
                if status is not None:
                    break
        body = dict(pipeline)
        answer = _upsert(call, "/pipelines", body)
        if answer["fullyQualifiedName"] != name:
            raise CatalogError(f"The server named pipeline {name} {answer['fullyQualifiedName']}")
        pipeline_ids[name] = answer["id"]
        if status is not None:
            call("PUT", "/pipelines/" + escape(name, safe="") + "/status", status)
            if not _status_contains(status, _pipeline_status(call, name)):
                raise CatalogError(f"The server did not preserve the status of pipeline {name}")
            pipeline_statuses[name] = status
    pipeline_targets: dict[str, set[str]] = defaultdict(set)
    pipeline_sources: dict[str, set[str]] = defaultdict(set)
    for edge in plan.get("service_lineage") or []:
        if "next" in edge:
            before, after = pipeline_ids.get(edge["pipeline"]), pipeline_ids.get(edge["next"])
            if before is None or after is None:
                raise CatalogError("Pipeline lineage names an unknown pipeline step")
            pipeline_targets[before].add(after)
            pipeline_sources[after].add(before)
            call("PUT", "/lineage", {"edge": {
                "fromEntity": {"id": before, "type": "pipeline"}, "toEntity": {"id": after, "type": "pipeline"},
                "description": edge["description"],
                "lineageDetails": {"description": edge["description"], "source": "PipelineLineage"}}})
            continue
        pipeline_id, table_id = pipeline_ids.get(edge["pipeline"]), ids.get(edge["table"])
        if pipeline_id is None or table_id is None:
            raise CatalogError("Pipeline lineage names an unknown pipeline or table")
        if edge.get("inbound"):
            pipeline_sources[pipeline_id].add(table_id)
            call("PUT", "/lineage", {"edge": {
                "fromEntity": {"id": table_id, "type": "table"}, "toEntity": {"id": pipeline_id, "type": "pipeline"},
                "description": edge["description"],
                "lineageDetails": {"description": edge["description"], "source": "PipelineLineage"}}})
            continue
        pipeline_targets[pipeline_id].add(table_id)
        call("PUT", "/lineage/pipeline/name/" + escape(edge["pipeline"], safe="")
             + "/table/name/" + escape(edge["table"], safe=""),
             {"description": edge["description"], "source": "PipelineLineage"})
    service = plan["service"]["name"]
    removed = {"tables": 0, "schemas": 0, "databases": 0, "lineage": 0,
               "pipeline_lineage": 0, "pipelines": 0, "pipeline_services": 0, "service_lineage": 0, "quality_cases": 0}
    for case in _stale_cases(plan, call):
        call("DELETE", f"/dataQuality/testCases/{case['id']}", params={"hardDelete": "true", "recursive": "true"})
        removed["quality_cases"] += 1
    for table in _listed(call, "/tables", {"service": service}, service):
        if table["fullyQualifiedName"] not in ids:
            call("DELETE", f"/tables/{table['id']}", params={"hardDelete": "true", "recursive": "true"})
            removed["tables"] += 1
    planned_schemas = {f"{s['database']}.{quote(s['name'])}" for s in plan["schemas"]}
    planned_databases = {fqn(service, d["name"]) for d in plan["databases"]}
    for database in _listed(call, "/databases", {"service": service}, service):
        if database["fullyQualifiedName"] not in planned_databases:
            call("DELETE", f"/databases/{database['id']}", params={"hardDelete": "true", "recursive": "true"})
            removed["databases"] += 1
            continue
        for schema in _listed(call, "/databaseSchemas", {"database": database["fullyQualifiedName"]}, service):
            if schema["fullyQualifiedName"] not in planned_schemas:
                call("DELETE", f"/databaseSchemas/{schema['id']}", params={"hardDelete": "true", "recursive": "true"})
                removed["schemas"] += 1
    ours = set(ids.values())
    upstream: dict[str, set] = defaultdict(set)
    for edge in plan["lineage"]:
        to, source = ids[edge["to"]], ids[edge["from"]]
        upstream[to].add(source)
        details = {"description": edge["description"], "columnsLineage": edge["columns"]}
        call("PUT", "/lineage", {"edge": {"fromEntity": {"id": source, "type": "table"},
                                          "toEntity": {"id": to, "type": "table"},
                                          "description": edge["description"], "lineageDetails": details}})
    for name, table_id in sorted(ids.items()):
        graph = call("GET", f"/lineage/table/name/{escape(name, safe='')}", params={"upstreamDepth": 1, "downstreamDepth": 0}) or {}
        for edge in graph.get("upstreamEdges") or []:
            stale = edge["fromEntity"] in ours and edge["fromEntity"] not in upstream[table_id]
            if edge["toEntity"] == table_id and stale:  # a link from another service is not ours to remove
                call("DELETE", f"/lineage/table/{edge['fromEntity']}/table/{table_id}")
                removed["lineage"] += 1

    pipeline_ids_set = set(pipeline_ids.values())
    for pipeline_fqn, pipeline_id in sorted(pipeline_ids.items()):
        graph = call("GET", "/lineage/pipeline/name/" + escape(pipeline_fqn, safe=""),
                     params={"upstreamDepth": 1, "downstreamDepth": 1}) or {}
        for edge in graph.get("downstreamEdges") or []:
            target_id = edge.get("toEntity")
            stale = edge.get("fromEntity") == pipeline_id and (target_id in ours or target_id in pipeline_ids_set) \
                and target_id not in pipeline_targets[pipeline_id]
            if stale:
                kind = "pipeline" if target_id in pipeline_ids_set else "table"
                call("DELETE", f"/lineage/pipeline/{pipeline_id}/{kind}/{target_id}")
                removed["pipeline_lineage"] += 1
        for edge in graph.get("upstreamEdges") or []:
            source_id = edge.get("fromEntity")
            stale = edge.get("toEntity") == pipeline_id and (source_id in ours or source_id in pipeline_ids_set) \
                and source_id not in pipeline_sources[pipeline_id]
            if stale:
                kind = "pipeline" if source_id in pipeline_ids_set else "table"
                call("DELETE", f"/lineage/{kind}/{source_id}/pipeline/{pipeline_id}")
                removed["pipeline_lineage"] += 1
    planned_pipeline_fqns = set(pipeline_ids)
    for service in pipeline_services:
        service_name = service["name"]
        for pipeline in _listed(call, "/pipelines", {"service": service_name}, service_name):
            if pipeline["fullyQualifiedName"] not in planned_pipeline_fqns:
                call("DELETE", f"/pipelines/{pipeline['id']}", params={"hardDelete": "true"})
                removed["pipelines"] = removed.get("pipelines", 0) + 1
    pipeline_differences = _pipeline_projection_differences(plan, call, set(ids), pipeline_statuses)
    if pipeline_differences:
        raise CatalogError("Pipeline projection readback failed: " + "; ".join(pipeline_differences))
    for service_name in retired_services:
        retired = call("GET", "/services/pipelineServices/name/" + escape(service_name, safe=""))
        if retired is None:
            continue
        if (retired.get("name") != service_name
                or retired.get("fullyQualifiedName") != service_name
                or retired.get("serviceType") != "CustomPipeline"
                or not retired.get("id")):
            raise CatalogError(f"Refusing to retire a pipeline service with unexpected identity: {service_name}")
        old_pipelines = _listed(call, "/pipelines", {"service": service_name}, service_name)
        call("DELETE", f"/services/pipelineServices/{retired['id']}",
             params={"recursive": "true", "hardDelete": "true"})
        if call("GET", "/services/pipelineServices/name/" + escape(service_name, safe="")) is not None:
            raise CatalogError(f"Retired pipeline service still exists: {service_name}")
        removed["pipeline_services"] = removed.get("pipeline_services", 0) + 1
        removed["pipelines"] = removed.get("pipelines", 0) + len(old_pipelines)
    if draft_terms:
        _draft_terms(plan, call)
    removed["service_lineage"] = _remove_service_links(plan, call)  # last: a lineage write brings them back
    return {"service": service, "tables": len(plan["tables"]), "lineage": len(plan["lineage"]),
            "pipelines": len(pipeline_ids), "quality_results_sent": quality_results_sent, "removed": removed}


def _stale_cases(plan: dict, call: Call) -> list[dict]:
    """The test cases of our service that the rules no longer name."""
    planned = {_case_fqn(case) for case in plan.get("quality_cases") or []}
    service = plan["service"]["name"]
    return [row for row in _listed(call, "/dataQuality/testCases", {}, service) if row["fullyQualifiedName"] not in planned]


def verify(plan: dict, call: Call, results: dict | None = None) -> dict:
    """Read back the owned metadata and lineage; never repair while checking."""
    differences = []

    def compare(expected, actual, where):
        _compare_metadata(expected, actual, where, differences)

    service = plan["service"]["name"]
    compare(plan["service"], call("GET", "/services/databaseServices/name/" + escape(service, safe="")), "service")
    identifiers = {}
    for collection, scope in (("databases", service), ("schemas", service), ("tables", service)):
        endpoint = "databaseSchemas" if collection == "schemas" else collection
        if collection == "schemas":
            listed = [row for database in plan["databases"] for row in _listed(
                call, "/databaseSchemas", {"database": fqn(service, database["name"])}, service)]
        else:
            listed = _listed(call, "/" + endpoint, {"service": scope}, scope)
        names = {r["fullyQualifiedName"]: r["id"] for r in listed}
        expected_names = set()
        for entry in plan.get(collection) or []:
            parent = entry.get("databaseSchema") or entry.get("database") or entry.get("service") or service
            name = parent + "." + quote(entry["name"])
            expected_names.add(name)
            actual = call("GET", f"/{endpoint}/name/{escape(name, safe='')}",
                          params={"fields": "owners"} if collection in ("schemas", "tables") else None)
            compare({key: value for key, value in entry.items() if key != "owner"}, actual, name)
            if "owner" in entry:
                _verify_owner(entry["owner"], actual, name, call, differences)
            elif collection == "tables" and any(o.get("name") == INGESTION_BOT for o in (actual or {}).get("owners") or []):
                differences.append(f"{name}.owners: {INGESTION_BOT} is shown as owner")
        if set(names) != expected_names:
            differences.append(collection + ": different membership")
        if collection == "tables":
            identifiers = names

    differences.extend(_pipeline_projection_differences(plan, call, set(identifiers)))
    retired_service = plan.get("retired_pipeline_service")
    if (retired_service
            and call("GET", "/services/pipelineServices/name/" + escape(retired_service, safe="")) is not None):
        differences.append("retired pipeline service remains: " + retired_service)
    differences.extend(sorted({f"{source['name']} -> {target['name']}: service link remains, publish again"
                               for source, target in _stored_service_links(plan, call)
                               + _shown_service_links(plan, call)}))

    for name, table_id in identifiers.items():
        graph = call("GET", "/lineage/table/name/" + escape(name, safe=""),
                     params={"upstreamDepth": 1, "downstreamDepth": 0}) or {}
        actual = {edge["fromEntity"]: edge for edge in graph.get("upstreamEdges") or []
                  if edge["toEntity"] == table_id and edge["fromEntity"] in identifiers.values()}
        expected = {identifiers.get(edge["from"]): edge for edge in plan["lineage"] if edge["to"] == name}
        if set(actual) != set(expected):
            differences.append(name + ": different lineage")
        for source in actual.keys() & expected.keys():
            wanted = expected[source]
            details = actual[source].get("lineageDetails") or {}
            compare(wanted["description"], details.get("description"), name + ".lineage.description")
            compare(wanted["columns"], details.get("columnsLineage") or [], name + ".lineage.columns")
    for mark in plan.get("profiles") or []:
        latest = (call("GET", f"/tables/{escape(mark['table'], safe='')}/tableProfile/latest") or {}).get("profile") or {}
        if (latest.get("timestamp"), latest.get("rowCount"), latest.get("columnCount")) != (
                mark["timestamp"], mark["rowCount"], mark["columnCount"]):
            differences.append(mark["table"] + ": profile changed, publish again")
    for mark in plan.get("data_class_marks") or []:
        held = call("GET", f"/tables/name/{escape(mark['table'], safe='')}", params={"fields": "tags"}) or {}
        if mark["tag"] not in {tag.get("tagFQN") for tag in held.get("tags") or []}:
            differences.append(mark["table"] + ": missing tag " + mark["tag"])
    wanted = {mark["table"] for mark in plan.get("certified_marks") or []}
    for name in _silver_tables(plan):
        if (_certified_index(call, name) is not None) != (name in wanted):
            differences.append(name + (": missing tag " if name in wanted else ": holds tag not in the rules ") + CERTIFIED_TAG)
    differences.extend(case["fullyQualifiedName"] + ": a quality case the rules no longer name" for case in _stale_cases(plan, call))
    signed_off = set(plan.get("certified_tables") or [])
    for case in plan.get("quality_cases") or []:  # a Certified dataset's rule has a result: one that never ran is a gap
        if case["name"].partition(".")[0] in signed_off:
            held = call("GET", "/dataQuality/testCases/name/" + escape(_case_fqn(case), safe=""),
                        params={"fields": "testCaseResult"}) or {}
            if not held.get("testCaseResult"):
                differences.append(_case_fqn(case) + ": Certified dataset rule has no result")
    for mark in plan.get("certifications") or []:
        held = call("GET", f"/tables/name/{escape(mark['table'], safe='')}", params={"fields": "certification"}) or {}
        if ((held.get("certification") or {}).get("tagLabel") or {}).get("tagFQN") != mark["tag"]:
            differences.append(mark["table"] + ": not certified " + mark["tag"])
    cases = {case["name"]: case for case in plan.get("quality_cases") or []}
    result_rows = _result_rows(results or {})
    quality_results_confirmed = 0
    for name, entries in sorted(result_rows.items()):
        case = cases.get(name)
        if not case:
            differences.append(name + ": quality result has no planned catalog case")
            continue
        where = _case_fqn(case)
        for result in entries:
            held = _result_history(call, case, result)
            wanted = _result_body(result)
            if len(held) != 1 or not _same_result(held[0], wanted):
                differences.append(where + ": result changed, publish again")
            else:
                quality_results_confirmed += 1
    return {"ok": not differences, "tables": len(plan["tables"]),
            "pipelines": len(plan.get("pipelines") or []),
            "quality_results_expected": sum(map(len, result_rows.values())),
            "quality_results_confirmed": quality_results_confirmed,
            "differences": differences}
