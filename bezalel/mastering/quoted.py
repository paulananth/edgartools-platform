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
    block = (settings.policy.get("kinds") or {}).get(settings.kind) or {}
    return [rule for rule in block.get("rules") or []
            if rule.get("family") == QUOTED_FAMILY and activated(settings.policy, settings.kind, rule, "merge")]


def _quoted(record: dict, rule: dict) -> str | None:
    return next(iter(identifier_values((record.get("cross_references") or {}).get(rule["cross_reference"]))), None)


def _name(record: dict) -> str | None:
    return (record["fields"].get("name") or {}).get("value")


class _Masters:
    """What the masters of the pairs hold, as the merges of this file leave them."""

    def __init__(self, store, settings, entities):
        contracts = settings.policy["kinds"][settings.kind]["identifiers"]
        self.normalizers = {n: c["normalizer"] for n, c in contracts.items() if (c.get("claim") or {}).get("reverse") == 1}
        self.held = {entity: {n: {prepare_matching_value(self.normalizers[n], v) for v in values} for n, values in found.items()}
                     for entity, found in store.identifiers_of(entities, sorted(self.normalizers)).items()}
        self.decisions = store.decisions_about(sorted(entities))
        self.reversed = {d["target"] for d in self.decisions if d["operation"] == "reverse"}
        self.moved: dict[str, str] = {}
        self.under = defaultdict(list)  # the live merges each master rests on
        for d in self.decisions:
            if d["operation"] == "merge" and d["decision_id"] not in self.reversed:
                self.join(d["left"], d["right"], d["decision_id"])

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


def _pairs(store, rule: dict, records) -> tuple[dict, dict]:
    """{(record, issuer's record): (its master, the issuer's record's master)} for this file's records of either source, and
    {record: its master} for the quoting source's whose quoted identifier no issuer's record answers."""
    values = {_quoted(r, rule) for r in records if r["source_code"] == rule["source"]}
    values |= {r["record_key"] for r in records if r["source_code"] == rule["holder_source"]}
    values = sorted(values - {None})
    quoting = {(value, subject): entity for value, subject, source, entity in store.named(rule["cross_reference"], values)
               if source == rule["source"] and entity} if values else {}
    issued = {value: subject_key(rule["holder_source"], value) for value in values}
    holders = store.bound(issued.values()) if quoting else {}
    pairs = {(subject, issued[value]): (entity, holders[issued[value]])
             for (value, subject), entity in quoting.items() if issued[value] in holders}
    answered = {subject for subject, _ in pairs}
    own = sorted({r["subject"] for r in records if r["source_code"] == rule["source"]} - answered)
    return pairs, store.bound(own) if own else {}


def _withheld(store, settings, alone: dict) -> set[tuple[str, str]]:
    """Each (record, other master holding an identifier it states and gave way on)."""
    stated = store.withheld(sorted(alone))
    wanted = defaultdict(set)
    for rows in stated.values():
        for row in rows:
            wanted[row["namespace"]].add(row["raw"])
    held = store.holders(wanted) if wanted else []
    kinds = store.kinds({entity for *_, entity in held})
    found = defaultdict(set)
    for namespace, value, entity in held:
        if kinds.get(entity) == settings.kind:
            found[(namespace, value)].add(entity)
    return {(subject, other) for subject, rows in stated.items() for row in rows
            for other in found[(row["namespace"], row["raw"])] if other != alone[subject]}


def settle(store, settings, records, merge_pair) -> tuple[int, int]:
    """Merge or send to review the masters this file's records name twice, once its records and masters are written.
    `merge_pair(decision, left, right)` merges two and returns the one that stays, then the one that goes. Returns how many
    merged and how many went to review."""
    merged, reviewed, looked = 0, {}, set()
    for rule in rules_of(settings):
        pairs, alone = _pairs(store, rule, records)
        looked |= {subject for subject, _ in pairs} | set(alone)
        pairs = {key: entities for key, entities in pairs.items() if entities[0] != entities[1]}
        withheld = _withheld(store, settings, alone) if alone else set()
        entities = {e for found in pairs.values() for e in found} | {e for subject, other in withheld for e in (alone[subject], other)}
        if not entities:
            continue
        masters = _Masters(store, settings, entities)
        members = defaultdict(list)
        bodies = [json.loads(body) for body in store.member_bodies(sorted({e for found in pairs.values() for e in found}))]
        views = current_record_views(bodies, settings.as_of) if bodies else {}
        for subject, entity in store.bound(sorted(views)).items():
            members[entity].append(subject)
        asked: dict[str, tuple] = {}
        key = lru_cache(None)(lambda name: prepare_matching_value(rule["key"], name) if name else None)
        for (subject, issuer), (left, right) in sorted(pairs.items()):
            others = [key(_name(views[s])) for s in members[right] if s != issuer and _name(views[s])]
            mine, theirs = masters.live(left), masters.live(right)
            if mine == theirs or subject not in views or issuer not in views or masters.kept_apart(mine, theirs):
                continue
            differ = masters.differ_on(mine, theirs)
            if differ & set(views[issuer]["identifiers"]):
                continue  # each has its own value of the quoted identifier: two things
            named = key(_name(views[subject]))
            if differ or not named or named != key(_name(views[issuer])) or others and named not in others:
                asked[subject] = (views[subject]["assertion_id"], left, right)
                continue
            decision = _decision(settings, rule, mine, theirs, [views[subject]["assertion_id"], views[issuer]["assertion_id"]],
                                 masters.under[mine] + masters.under[theirs])
            masters.join(*merge_pair(decision, mine, theirs), decision["decision_id"])
            merged += 1
        stated = {r["subject"]: r["assertion_id"] for r in records}
        asked.update({subject: (stated[subject], alone[subject], other) for subject, other in withheld})
        # Asked once every merge is made: a later record of this file may have settled the pair.
        reviewed.update({subject: assertion for subject, (assertion, left, right) in asked.items()
                         if masters.live(left) != masters.live(right)
                         and not masters.kept_apart(masters.live(left), masters.live(right))})
    store.close_reviews(REVIEW, sorted(looked - set(reviewed)))
    store.open_reviews(REVIEW, sorted(reviewed.items()))
    return merged, len(reviewed)
