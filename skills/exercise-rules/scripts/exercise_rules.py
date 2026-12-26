"""Run every active rule on invented cases with hand-written answers, through the code a load runs.

    exercise_rules.py --cases <cases.yaml> [--all]

A rule works when each of its cases gives the written answer. A rule with no case fails the run. The matching rules need a
store: `matching` takes one, and `tests/storage_adapters/test_rules_exercised.py` gives it a disposable one.
"""

from __future__ import annotations

import argparse
import copy
import sys
from collections import Counter
from fnmatch import fnmatchcase
from itertools import permutations
from pathlib import Path
from typing import Any, Iterator, NamedTuple

from bezalel.mastering import merge
from bezalel.mdm import activation, adapters, classification, quality, waterfall, waterfall_passes
from bezalel.mdm.evidence import assertion, subject_key
from bezalel.mdm.identifier_types import TYPES
from bezalel.rules import files
from bezalel.silver_writer import checks

WORKS, WRONG, NO_CASE, INACTIVE, UNUSED = "works", "does not work", "no case", "not active", "changes nothing"
# These only name the identifier a rule looks up; switching the rule off covers them.
NAMES_THE_IDENTIFIER = {"identifier_match@1", "identifier_cardinality@1", "kind_equal@1"}
AS_OF = "2026-01-02T00:00:00+00:00"
PUBLICATION = {"publication_key": "invented", "revision": 1, "artifact_sha256": "a" * 64, "member": "invented"}


class Result(NamedTuple):
    family: str
    rule: str
    status: str
    detail: str = ""


def judged(family: str, rule: str, answers: list[tuple[Any, Any]]) -> Result:
    """`answers` holds (written, given) for each case."""
    wrong = [f"written {written!r}, given {given!r}" for written, given in answers if written != given]
    return Result(family, rule, NO_CASE if not answers else WRONG if wrong else WORKS, "; ".join(wrong))


def _contracts() -> dict[str, dict]:
    found = {}
    for path in sorted(files.sources_root().glob("*/source.yaml")):
        for code, body in (files.source(path.parent.name).get("dataset_contracts") or {}).items():
            found[code] = body["contract"]
    return found


def identifiers(cases: dict) -> Iterator[Result]:
    """Each identifier type: what it keeps, what it refuses and why, and which values it takes as the same."""
    for name, identifier_type in sorted(TYPES.items()):
        case = cases.get(name) or {}

        def key(value):
            kept = identifier_type.refusal(value)[0]
            return identifier_type.normalize(kept) if identifier_type.normalizer_name else kept

        answers = [((kept, None), identifier_type.refusal(raw)) for raw, kept in case.get("kept") or []]
        answers += [(reason, identifier_type.refusal(raw)[1]) for raw, reason in case.get("refused") or []]
        answers += [(f"{one} and {other} the same: {same}", f"{one} and {other} the same: {key(one) == key(other)}")
                    for same, pairs in ((True, case.get("same") or []), (False, case.get("different") or []))
                    for one, other in pairs]
        yield judged("identifier type", name, answers)


def _placed(path: str, value) -> dict:
    record: dict = {"fields": {}, "matching": {}}
    quality._set(record, path, value)
    return record


def record_checks(cases: dict) -> Iterator[Result]:
    """Each value fix and each check of a master record, alone, on a value it must act on and one it must leave."""
    for code, contract in _contracts().items():
        block, case = contract.get("quality") or {}, cases.get(code) or {}
        for item in block.get("fixes") or []:
            answers = []
            for given in case.get(item["id"]) or []:
                record = {"fields": {}, "matching": {}, **copy.deepcopy(given["given"])}
                quality.apply({"version": "case", "fixes": [item]}, record["fields"], record["matching"])
                answers += [(value, quality._get(record, path)) for path, value in given["gives"].items()]
            yield judged("value fix", f"{code} {item['id']}", answers)
        for item in block.get("dq_checks") or []:
            found = case.get(item["id"]) or {}
            answers = [(f"{value!r} {word}", f"{value!r} {'fails' if _fails(item, value) else 'passes'}")
                       for word in ("fails", "passes") for value in found.get(word, [])]
            yield _both(judged("record check", f"{code} {item['id']}", answers), found)


def _fails(item: dict, value) -> bool:
    record = _placed(item["value"], copy.deepcopy(value))
    try:
        result = quality.apply({"version": "case", "dq_checks": [item]}, record["fields"], record["matching"])
    except adapters.UnsupportedRecord:
        return True
    return bool(result["checks"][item["id"]]["rows_failed"])


def _both(result: Result, case: dict) -> Result:
    """A check proves nothing until one value fails it and one passes."""
    return result if case.get("fails") and case.get("passes") else result._replace(status=NO_CASE)


def silver_checks(cases: dict) -> Iterator[Result]:
    """Each check of a silver table. A case is found by the check's id, which says what must be true; `*` covers the same
    rule on another column. A value stands for a one-row delivery; `{rows, failed}` is a delivery and its failing rows.
    A check that lists words needs each of them in its case."""
    for path in sorted(files.sources_root().glob("*/silver-*.yaml")):
        spec = files.load(path)
        for item in spec.get("dq_checks") or []:
            case = next((body for name, body in cases.items() if fnmatchcase(item["id"], name)), {})
            answers = []
            for word in ("fails", "passes"):
                for value in case.get(word, []):
                    whole = isinstance(value, dict)
                    rows = value["rows"] if whole else [{item["column"]: value}]
                    _, report = checks.run({"dq_checks": [item]}, copy.deepcopy(rows))
                    answers.append(((value, value.get("failed", 0) if whole else int(word == "fails")),
                                    (value, report["checks"][item["id"]]["rows_failed"])))
            yield _both(judged("silver check", f"{spec['table']} {item['id']}", answers), case)


def classifications(cases: dict, policy: dict) -> Iterator[Result]:
    """Each step of each rule that says what a record is: one record that this step, and no earlier one, decides."""
    for entity_type, block in policy["kinds"].items():
        for rule in block["rules"]:
            if rule["family"] != "classification":
                continue
            for step in rule["steps"]:
                name = str(step["step"])
                case = (cases.get(rule["rule_id"]) or {}).get(name)
                answers = [((case["gives"], name), classification.fired(rule, case["record"], block))] if case else []
                yield judged("what a record is", f"{rule['rule_id']} step {name}", answers)


def readings(cases: dict, policy: dict) -> Iterator[Result]:
    """Each check that sets a source record aside, and each link a source record states."""
    for code, contract in _contracts().items():
        case, adapter = cases.get(code) or {}, contract["adapter"]

        def read(row):
            try:
                return adapters.normalize(row, source_code=code, contract=contract, publication=PUBLICATION, policy=policy)
            except adapters.UnsupportedRecord as error:
                return error.reason

        tables = ((adapter.get("reading") or {}).get("read") or {}).get("tables") or {}
        checked = [item["column"] for table in tables.values() for item in table.get("dq_checks") or []]
        for name in dict.fromkeys([*checked, *_refusals(contract)]):
            answers = [(reason, read(row)) for reason, row in (case.get("set_aside") or {}).get(name, [])]
            yield judged("record set aside", f"{code} {name}", answers)
        given = [(each["gives"], read(each["row"])) for each in case.get("links") or []]
        for spec in adapter.get("relationships") or []:
            for stated in spec.get("type_values", {}).values() or [spec["type"]]:
                name = " ".join(filter(None, (stated, spec.get("capacity"), "to", spec["target_source"])))
                mine = [([_written(link) for link in written], [_stated(link) for link in found["relationships"]]
                         if isinstance(found, dict) else found) for written, found in given if any(
                    (link["type"], link.get("capacity"), link["to"].split(" ")[0])
                    == (stated, spec.get("capacity"), spec["target_source"]) for link in written)]
                yield judged("link", f"{code} {name}", mine)


def _refusals(contract: dict) -> list[str]:
    """The reasons a contract sets a record aside for besides its column checks: an assertion of its reading, or what its
    links say of their ends, dates, status and the one item they need."""
    adapter = contract["adapter"]
    asserted = [each["reason"] for each in ((adapter.get("reading") or {}).get("read") or {}).get("assertions") or []]
    links = adapter.get("relationships") or []
    stated = [link[part]["reason"] for link in links for part in ("ends", "interval", "status") if part in link]
    stated += [one["one"] for link in links for one in (link.get("find") or {}).values() if "one" in one]
    return [reason for reason in [*asserted, *stated] if reason in contract["nonblocking_deferred_reasons"] or reason in stated]


def _written(link: dict) -> dict:
    """A written link, its ends (`<source> <record key>`) as the engine names them."""
    ends = {end: subject_key(*link[end].split(" ", 1)) for end in ("start", "to") if end in link}
    return {"capacity": None, "held": None, "from": None, "start": None, **link, **ends}


def _stated(link: dict) -> dict:
    return {"type": link["type"], "capacity": link.get("capacity"), "held": link.get("held"), "from": link["valid_from"],
            "start": link.get("source_subject"), "to": link["target_subject"]}


def _record(entity_type: str, body: dict, policy: dict) -> dict:
    """The case's record, as its reading hands it on: a value the source only quotes is one of its `references`."""
    for name in body.get("identifiers", {}):
        if body["source"] not in policy["kinds"][entity_type]["identifiers"][name]["sources"]:
            raise ValueError(f"{body['source']} issues no {name}: the case states it under `references`")
    body = copy.deepcopy(body)
    return assertion(source_code=body.pop("source"), record_key=body.pop("key"), publication_key="invented", revision=1,
                     effective_at=body.pop("effective_at", None), kind=entity_type, fields=body.pop("fields", {"name": "INVENTED"}),
                     cross_references=body.pop("references", None), provenance={"matching": body.pop("matching", {})},
                     identifiers=body.pop("identifiers", {}), **body)


def outcome(store, entity_type: str, case: dict, policy: dict) -> str:
    """What became of the case's record: it joins a record of `held`, creates its own master, merges two, or waits."""
    settings = merge.Settings(policy, "invented-digest", entity_type, AS_OF)
    held, record = [_record(entity_type, body, policy) for body in case.get("held") or []], _record(entity_type, case["record"], policy)
    for each in held:
        merge.merge_file(store, settings, [each])
    if left := case.get("paired"):
        spec = waterfall_passes.spec(policy)
        merge.apply_pairs(store, settings, left, _paired(store, left, record, spec, case.get("address_used_by", 1)),
                          comparison=spec["comparison"])
    before = store.bound([each["subject"] for each in held])
    merge.merge_file(store, settings, [record])
    bound = store.bound([record["subject"], *before])
    if len(set(before.values())) > len({bound[subject] for subject in before}):
        return "merges"
    mine = bound.get(record["subject"])
    return "waits" if mine is None else "joins" if mine in {bound[s] for s in before} else "creates"


def _paired(store, left: str, record: dict, spec: dict, used_by: int) -> dict:
    """What the name matching passes pair the record with, among the stored records of `left`, each address of theirs used
    by `used_by` records. The record is the whole publication, and has no other name."""
    fields = {name: claim.get("value") for name, claim in record["fields"].items()}
    right = waterfall_passes.right_of(record, frozenset(), spec["comparison"], waterfall_passes.normalizer(
        spec["right_normalizer"]), eligible=waterfall_passes.eligible(fields, spec))
    lefts = waterfall.stored_lefts(store, left, spec) * used_by  # an address counts once for each record given
    return waterfall.assignments(lefts, [right], spec, right_addresses=Counter())


def _without(policy: dict, entity_type: str, rule_id: str, condition: int | None = None) -> dict:
    """The rules with one rule switched off, or with one of its conditions taken out."""
    changed = copy.deepcopy(policy)
    if condition is None:
        changed["automatic_rules"] = [each for each in changed["automatic_rules"]
                                      if (each["kind"], each["rule_id"]) != (entity_type, rule_id)]
    else:
        rule = next(each for each in changed["kinds"][entity_type]["rules"] if each["rule_id"] == rule_id)
        del rule["when"][condition]
    return changed


def _accepted(policy: dict) -> bool:
    """Whether the engine takes these rules: one that must state a condition is refused without it."""
    try:
        activation.check_policy(policy)
    except activation.Conflict:
        return False
    return True


def matching(cases: dict, policy: dict, fresh) -> Iterator[Result]:
    """Each rule that joins or creates. `fresh()` opens an empty mastering store. The cases must give their written answers,
    and at least one must change with the rule off: otherwise another rule does its work. So must one for each condition."""
    active = {(each["kind"], each["rule_id"]) for each in policy["automatic_rules"]}

    def answers(entity_type, mine, rules):
        found = []
        for case in mine:
            with fresh() as store:
                found.append(outcome(store, entity_type, case, rules))
        return found

    for entity_type, block in policy["kinds"].items():
        for rule in block["rules"]:
            if rule["family"] == "classification":
                continue
            name = rule["rule_id"]
            if (entity_type, name) not in active:
                yield Result("matching rule", name, INACTIVE)
                continue
            mine = cases.get(name) or []
            given = answers(entity_type, mine, policy)
            result = judged("matching rule", name, list(zip([case["gives"] for case in mine], given)))
            if result.status == WORKS and answers(entity_type, mine, _without(policy, entity_type, name)) == given:
                result = result._replace(status=WRONG, detail="with the rule off every answer is the same")
            yield result
            for number, test in enumerate(rule.get("when") or []) if result.status == WORKS else ():
                rest = _without(policy, entity_type, name, number)
                if test["primitive"] not in NAMES_THE_IDENTIFIER and _accepted(rest) and answers(entity_type, mine, rest) == given:
                    yield Result("condition", f"{name} {test['primitive']}", UNUSED, "taken out, every answer is the same")


def winners(cases: list, policy: dict, fresh) -> Iterator[Result]:
    """Which source's value a master shows: each source of the written order in turn is the first to state the field."""
    seen = set()
    for case in cases:
        order, answers = case["order"], []
        for first in range(len(order)):
            stated = [_record(case["kind"], {"key": body["source"], **body, "fields": {**body.get("fields", {}),
                              **({case["field"]: body["source"]} if number >= first else {})}}, policy) for number, body in enumerate(order)]
            tied = [_record(case["kind"], {"fields": {}, **body, "key": "tie"}, policy) for body in case.get("with") or []]
            with fresh() as store:
                for each in [*tied, *reversed(stated)]:
                    merge.merge_file(store, merge.Settings(policy, "invented-digest", case["kind"], AS_OF), [each])
                bound = store.bound([each["subject"] for each in stated])
                shown = [f"{each['source_code']} waits" for each in stated if each["subject"] not in bound]
                shown += [(body["fields"].get(case["field"]) or {}).get("value")
                          for body in store.master_bodies(sorted(set(bound.values()))).values()]
            answers.append(([order[first]["source"]], shown))
        seen |= {(case["kind"], body["source"]) for body in order}
        yield judged("source that wins", f"{case['kind']} {case['field']}: {', '.join(b['source'] for b in order)}", answers)
    contracts = _contracts()
    for entity_type, block in policy["kinds"].items():
        for source in block["defaults"]["sources"]:
            if (entity_type, source) not in seen and _states_a_field(contracts[source]):
                yield Result("source that wins", f"{entity_type} {source}", NO_CASE)


def together(cases: list, policy: dict, fresh) -> Iterator[Result]:
    """Several sources' records of the same things, merged one file each in every order they can arrive, or in the one listed
    when the case is `as_listed`: each order must end in the written masters, each showing its written value."""
    for case in cases:
        field, records = case["field"], [_record(case["kind"], body, policy) for body in case["records"]]
        keys = {record["subject"]: body["key"] for record, body in zip(records, case["records"])}
        written = sorted((sorted(master["of"]), master["shows"]) for master in case["masters"])
        given = Counter()
        for order in [records] if case.get("as_listed") else permutations(records):
            with fresh() as store:
                for each in order:
                    merge.merge_file(store, merge.Settings(policy, "invented-digest", case["kind"], AS_OF), [each])
                bound = store.bound(keys)
                shown = {entity: (body["fields"].get(field) or {}).get("value")
                         for entity, body in store.master_bodies(sorted(set(bound.values()))).items()}
                reviewed = store.under_review(but_for="binding_required")
            found = [(sorted(keys[s] for s in bound if bound[s] == entity), value) for entity, value in shown.items()]
            alone = [([keys[s]], "review" if s in reviewed else "waits") for s in keys if s not in bound]
            given[repr(sorted([*found, *alone]))] += 1
        wrong = [f"{number} of {given.total()} orders give {answer}" for answer, number in given.items() if answer != repr(written)]
        yield Result("sources together", f"{case['kind']}: {case['says']}", WRONG if wrong else WORKS, "; ".join(wrong))


def _states_a_field(contract: dict) -> bool:
    columns = contract["adapter"]["reading"]["read"]["tables"]["mapped"]["columns"]
    return bool(columns["fields"]["object"]["fields"])


def storeless(cases: dict, policy: dict) -> list[Result]:
    return [*identifiers(cases["identifiers"]), *record_checks(cases["records"]), *silver_checks(cases["silver"]),
            *classifications(cases["classification"], policy), *readings(cases["readings"], policy)]


def stored(cases: dict, policy: dict, fresh) -> list[Result]:
    return [*matching(cases["matching"], policy, fresh), *winners(cases["winners"], policy, fresh),
            *together(cases["together"], policy, fresh)]


def report(results: list[Result], everything: bool = False) -> str:
    counts = Counter((each.family, each.status) for each in results)
    lines = [f"{number:5}  {family}: {status}" for (family, status), number in sorted(counts.items())]
    return "\n".join(lines + [f"{each.status}: {each.family} {each.rule}  {each.detail}".rstrip()
                              for each in results if everything or each.status != WORKS])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--all", action="store_true", help="name the rules that work too")
    args = parser.parse_args(argv)
    results = storeless(files.load(args.cases), files.policy())
    print(report(results, args.all))
    return int(any(each.status in (WRONG, NO_CASE) for each in results))


if __name__ == "__main__":
    sys.exit(main())
