"""Masters one record names, when its source quotes an identifier another source issues (the `quoted_identifier` rules).

A quoted identifier is evidence and not proof: filers state an affiliate's or a sponsor's. The record's master and the master of the
issuer's own record are one when the names agree too, and no identifier that takes one value has two. Everything else that names two
masters goes to a data steward, except a pair a steward has already split and one whose quoted identifiers differ."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from functools import lru_cache

from bezalel.mdm.activation import activated
from bezalel.mdm.evidence import subject_key
from bezalel.mdm.matching import QUOTED_FAMILY
from bezalel.mdm.primitives import prepare_matching_value
from bezalel.mdm.store import identifier_values
from bezalel.rules.source_engine import current_record_views

REVIEW = "possible_same_master"


def rules_of(settings) -> list[dict]:
    block = (settings.policy.get("kinds") or {}).get(settings.entity_type) or {}
    return [rule for rule in block.get("rules") or []
            if rule.get("family") == QUOTED_FAMILY and activated(settings.policy, settings.entity_type, rule, "merge")]


def _quoted(record: dict, rule: dict) -> str | None:
    return next(iter(identifier_values((record.get("cross_references") or {}).get(rule["cross_reference"]))), None)


def _name(record: dict) -> str | None:
    return (record["fields"].get("name") or {}).get("value")


class _Masters:
    """What the masters of the pairs hold, as the merges of this file leave them."""

    def __init__(self, store, settings, entities):
        contracts = settings.policy["kinds"][settings.entity_type]["identifiers"]
        self.normalizers = {n: c["normalizer"] for n, c in contracts.items() if (c.get("claim") or {}).get("reverse") == 1}
        self.held = {entity: {n: {prepare_matching_value(self.normalizers[n], v) for v in values} for n, values in found.items()}
                     for entity, found in store.identifiers_of(entities, sorted(self.normalizers)).items()}
        self.decisions = store.decisions_about(sorted(entities))
        self.reversed = {d["target"] for d in self.decisions if d["operation"] == "reverse"}
        self.moved: dict[str, str] = {}
        self.under = defaultdict(list)  # the live merges each master rests on
        entities = set(entities)  # live today; a stored merge does not say which of its two stayed
        for d in self.decisions:
            if d["operation"] == "merge" and d["decision_id"] not in self.reversed:
                pair = (d["left"], d["right"])
                self.join(*(pair[::-1] if self.live(pair[1]) in entities else pair), d["decision_id"])

    def live(self, entity: str) -> str:
        while entity in self.moved:
            entity = self.moved[entity]
        return entity

    def join(self, keep: str, gone: str, decision_id: str) -> None:
        keep, gone = self.live(keep), self.live(gone)
        self.under[keep].append(decision_id)
        if keep != gone:
            self.under[keep] += self.under.pop(gone, [])
            self.moved[gone] = keep
            mine = self.held.setdefault(keep, {})
            for namespace, values in self.held.pop(gone, {}).items():
                mine[namespace] = mine.get(namespace, set()) | values

    def kept_apart(self, left: str, right: str) -> bool:
        """A steward split or excluded this pair."""
        return any({self.live(d["left"]), self.live(d["right"])} == {left, right} for d in self.decisions
                   if d["operation"] == "exclude" or d["operation"] == "merge" and d["decision_id"] in self.reversed)

    def differ_on(self, left: str, right: str) -> set[str]:
        """The identifiers that take one value and have two."""
        mine, theirs = self.held.get(left, {}), self.held.get(right, {})
        return {n for n in self.normalizers if mine.get(n) and theirs.get(n) and not mine[n] & theirs[n]}


def _decision(settings, rule: dict, left: str, right: str, evidence: list[str], depends_on: list[str]) -> dict:
    core = {"operation": "merge", "actor": f"rule:{rule['rule_id']}@{rule['version']}",
            "reason": f"quoted_identifier {rule['cross_reference']}", "at": settings.as_of, "left": left, "right": right,
            "depends_on": sorted(depends_on), "evidence": evidence, "rule_id": rule["rule_id"], "rule_version": rule["version"]}
    return {**core, "decision_id": hashlib.sha256(json.dumps(core, sort_keys=True).encode()).hexdigest()}


def _views(store, settings, entities) -> dict[str, dict]:
    """{record: its current view} for every record of these masters. A revision dated after the load is not current yet."""
    bodies = [json.loads(body) for body in store.member_bodies(sorted(entities))]
    return current_record_views(bodies, settings.as_of) if bodies else {}


def _withheld(store, settings, alone: dict) -> set[tuple[str, str]]:
    """Each (record, other master holding an identifier it states and gave way on)."""
    stated = store.withheld(sorted(alone))
    wanted = defaultdict(set)
    for rows in stated.values():
        for row in rows:
            wanted[row["namespace"]].add(row["raw"])
    held = store.holders(wanted) if wanted else []
    entity_types = store.entity_types({entity for *_, entity in held})
    found = defaultdict(set)
    for namespace, value, entity in held:
        if entity_types.get(entity) == settings.entity_type:
            found[(namespace, value)].add(entity)
    return {(subject, other) for subject, rows in stated.items() for row in rows
            for other in found[(row["namespace"], row["raw"])] if other != alone[subject]}


def _look(store, settings, rule: dict, records) -> tuple[dict, dict, dict, dict]:
    """Every quoting record of the masters these records concern, as it stands: {(record, issuer's record): (its master, the issuer's record's
    master)}, {record: its master} where no issuer's record answers, every view of those masters, and each view's master."""
    subjects = {r["subject"] for r in records if r["source_code"] == rule["source"]}
    issued = sorted({r["record_key"] for r in records if r["source_code"] == rule["holder_source"]})
    if issued:
        subjects |= {subject for _, subject, source, _ in store.named(rule["cross_reference"], issued) if source == rule["source"]}
    mine = store.bound(sorted(subjects)) if subjects else {}
    views = _views(store, settings, set(mine.values())) if mine else {}
    mine = store.bound(sorted(s for s, view in views.items() if view["source_code"] == rule["source"])) if views else {}
    quoted = {s: _quoted(views[s], rule) for s in mine}
    issuers = {s: subject_key(rule["holder_source"], value) for s, value in quoted.items() if value}
    holders = store.bound(sorted(set(issuers.values()))) if issuers else {}
    if others := set(holders.values()) - set(mine.values()):
        views |= _views(store, settings, others)
    pairs = {(s, issuer): (mine[s], holders[issuer]) for s, issuer in issuers.items() if issuer in holders and issuer in views}
    answered = {s for s, _ in pairs}
    return pairs, {s: mine[s] for s in quoted if s not in answered}, views, store.bound(sorted(views)) if views else {}


def _settle(store, settings, rule: dict, records, merge_pair) -> tuple[int, set, dict, set]:
    """One rule over these records: how many masters merged, the records looked at, {record: (assertion, master, other master)}
    for a data steward, and the masters that merged."""
    pairs, alone, views, master_of = _look(store, settings, rule, records)
    looked = {s for s, _ in pairs} | set(alone)
    pairs = {key: found for key, found in pairs.items() if found[0] != found[1]}
    withheld = _withheld(store, settings, alone) if alone else set()
    entities = {e for found in pairs.values() for e in found} | {e for s, other in withheld for e in (alone[s], other)}
    if not entities:
        return 0, looked, {}, set()
    masters = _Masters(store, settings, entities)
    contracts = settings.policy["kinds"][settings.entity_type]["identifiers"]
    own = {n for n in masters.normalizers if rule["holder_source"] in (contracts[n].get("sources") or ())}  # what the issuer issues
    key = lru_cache(None)(lambda name: prepare_matching_value(rule["key"], name) if name else None)
    names = defaultdict(dict)  # {master: {record: its name}}
    for subject, entity in master_of.items():
        if name := key(_name(views[subject])):
            names[entity][subject] = name

    def identity(subject) -> set:
        return {prepare_matching_value(contracts[rule["identifier"]]["normalizer"], value)
                for value in identifier_values(views[subject]["identifiers"].get(rule["identifier"]))}

    def agrees(subject, issuer, left, right) -> bool:
        """Both records have one name, and each one's master holds it in another of its records, where it has any: either record
        may sit on the wrong master. A record under the quoting record's own identifier is the same thing, whatever its name."""
        name, same = names[left].get(subject), identity(subject)
        others = [[n for s, n in names[left].items() if s != subject and not same & identity(s)],
                  [n for s, n in names[right].items() if s != issuer]]
        return bool(name) and name == names[right].get(issuer) and all(name in o for o in others if o)

    named = {pair for pair, found in pairs.items() if agrees(*pair, *found)}
    issuers = defaultdict(set)  # an adviser that states two of the identifier under its own name is no evidence for either
    for subject, issuer in named:
        issuers[pairs[(subject, issuer)][0]].add(issuer)
    merged, asked, joined = 0, {}, set()
    for (subject, issuer), (left, right) in sorted(pairs.items()):
        mine, theirs = masters.live(left), masters.live(right)
        if mine == theirs or masters.kept_apart(mine, theirs):
            continue
        differ = masters.differ_on(mine, theirs)
        if differ & own:
            continue  # each has its own value of the quoted identifier: two things
        if differ or (subject, issuer) not in named or len(issuers[left]) > 1:
            asked[subject] = (views[subject]["assertion_id"], left, right)
            continue
        decision = _decision(settings, rule, mine, theirs, [views[subject]["assertion_id"], views[issuer]["assertion_id"]],
                             masters.under[mine] + masters.under[theirs])
        keep, gone = merge_pair(decision, mine, theirs)
        masters.join(keep, gone, decision["decision_id"])
        joined = (joined - {gone}) | {keep}
        merged += 1
    for subject, other in sorted(withheld):
        asked[subject] = (views[subject]["assertion_id"], alone[subject], other)

    def open_still(left, right) -> bool:
        """Asked once every merge is made: a later record may have answered it."""
        left, right = masters.live(left), masters.live(right)
        return left != right and not masters.kept_apart(left, right) and not masters.differ_on(left, right) & own

    return merged, looked, {s: found for s, found in asked.items() if open_still(*found[1:])}, joined


def settle(store, settings, records, merge_pair) -> tuple[int, int]:
    """Merge or send to review the masters this file's records name twice, once its records and masters are written.
    `merge_pair(decision, left, right)` merges two and returns the one that stays, then the one that goes. A merge can answer the
    review of another record of the two, so their records are looked at again. Returns how many merged and how many went to review."""
    merged, asked, looked, moved = 0, {}, set(), {}

    def merging(decision, left, right):
        keep, gone = merge_pair(decision, left, right)
        moved[gone] = keep
        return keep, gone

    def live(entity):
        while entity in moved:
            entity = moved[entity]
        return entity

    for rule in rules_of(settings):
        todo, seen = records, set()
        while todo:
            count, these, questions, joined = _settle(store, settings, rule, todo, merging)
            merged, seen = merged + count, seen | these
            asked.update(questions)
            todo = [v for s, v in _views(store, settings, joined).items()
                    if v["source_code"] == rule["source"] and s not in seen] if joined else []
        looked |= seen
    reviewed = {s: assertion for s, (assertion, left, right) in asked.items() if live(left) != live(right)}
    store.close_reviews(REVIEW, sorted(looked - set(reviewed)))
    store.open_reviews(REVIEW, sorted(reviewed.items()))
    return merged, len(reviewed)
